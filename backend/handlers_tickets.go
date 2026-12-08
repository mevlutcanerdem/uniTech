package main

import (
	"context"
	"errors"
	"io"
	"log/slog"
	"net/http"
	"sort"
	"strconv"
	"strings"
	"time"
)

func itoaInt(i int) string { return strconv.Itoa(i) }

func (a *App) createTicket(w http.ResponseWriter, r *http.Request) {
	u := userFrom(r)
	if !u.IsStaff() {
		if ok, wait := a.limits.Tickets.Allow(itoaInt(u.ID)); !ok {
			tooMany(w, wait, "kısa sürede çok fazla bildirim gönderdin, biraz sonra tekrar dene")
			return
		}
	}
	var in struct {
		Category, Building, Room, Title, Description, Priority string
		Nature                                                 string
		RequesterUnit                                          string `json:"requester_unit"`
	}
	if !readJSON(w, r, &in) {
		return
	}
	var errs []string
	if _, ok := Categories[in.Category]; !ok {
		errs = append(errs, "arıza türü")
	}
	if _, ok := Priorities[in.Priority]; !ok {
		errs = append(errs, "aciliyet")
	}
	if in.Nature == "" {
		in.Nature = DefaultNature
	}
	if _, ok := Natures[in.Nature]; !ok {
		errs = append(errs, "iş talep niteliği")
	}
	unit, okUnit := clean(in.RequesterUnit, 80)
	if !okUnit {
		errs = append(errs, "birim / unvan")
	}
	building, ok1 := clean(in.Building, 60)
	room, ok2 := clean(in.Room, 60)
	title, ok3 := clean(in.Title, 100)
	desc, ok4 := clean(in.Description, 2000)
	if building == "" || !ok1 {
		errs = append(errs, "bina")
	}
	if !ok2 {
		errs = append(errs, "kat / oda")
	}
	if title == "" || !ok3 {
		errs = append(errs, "kısa başlık")
	}
	if desc == "" || !ok4 {
		errs = append(errs, "açıklama")
	}
	if len(errs) > 0 {
		writeErr(w, 400, "eksik veya hatalı alan: "+strings.Join(errs, ", "), "invalid")
		return
	}
	t, err := a.store.CreateTicket(r.Context(), Ticket{
		Category: in.Category, Nature: in.Nature, RequesterUnit: unit, Building: building, Room: room, Title: title, Description: desc,
		Priority: in.Priority, ReporterID: u.ID, ReporterName: u.Name, ReporterEmail: u.Email,
	})
	if err != nil {
		slog.Error("arıza kaydı", "err", err)
		writeErr(w, 500, "arıza kaydedilemedi")
		return
	}
	a.hub.Publish(ticketEvent("created", t, u.ID))
	writeJSON(w, 201, present(u, t, false))
}

func (a *App) listTickets(w http.ResponseWriter, r *http.Request) {
	u := userFrom(r)
	q := r.URL.Query()
	f := TicketFilter{Status: q.Get("status"), Category: q.Get("category"), Query: q.Get("q")}
	if n, err := strconv.Atoi(q.Get("limit")); err == nil && n > 0 {
		f.Limit = min(n, 1000)
	}
	switch q.Get("assignee") {
	case "me":
		f.AssigneeID = u.ID
	case "none":
		f.Unassigned = true
	}
	// Öğrenciler sadece kendi bildirimlerini görür; ekip scope=mine ile kendininkini isteyebilir.
	if !u.IsStaff() || !u.Verified || q.Get("scope") == "mine" {
		f.ReporterID = u.ID
	}
	ts, err := a.store.ListTickets(r.Context(), f)
	if err != nil {
		slog.Error("liste", "err", err)
		writeErr(w, 500, "arızalar alınamadı")
		return
	}
	for i := range ts {
		ts[i] = present(u, ts[i], false)
	}
	writeJSON(w, 200, ts)
}

// visibleTicket arızayı sahibi veya ekip için döner; diğerleri için bulunamadı.
func (a *App) visibleTicket(w http.ResponseWriter, r *http.Request, id int) (Ticket, bool) {
	t, err := a.store.TicketByID(r.Context(), id)
	u := userFrom(r)
	if err != nil || (!(u.IsStaff() && u.Verified) && t.ReporterID != u.ID) {
		if err != nil && !isNotFound(err) {
			slog.Error("arıza", "id", id, "err", err)
		}
		writeErr(w, 404, "arıza bulunamadı", "not_found")
		return Ticket{}, false
	}
	return t, true
}

func (a *App) getTicket(w http.ResponseWriter, r *http.Request) {
	id, ok := idParam(r)
	if !ok {
		writeErr(w, 404, "arıza bulunamadı", "not_found")
		return
	}
	t, ok := a.visibleTicket(w, r, id)
	if !ok {
		return
	}
	u := userFrom(r)
	if u.IsStaff() && u.Verified {
		sim, err := a.store.SimilarTickets(r.Context(), t, t.CreatedAt.Add(-SimilarWindow), 5)
		if err != nil {
			slog.Error("benzer arızalar", "id", id, "err", err)
		}
		t.Similar = sim
	}
	// ?form=1: resmî İş Talep Formu için (amir, yönetici veya talep eden kişinin kendisi açık isim görür).
	writeJSON(w, 200, present(u, t, r.URL.Query().Get("form") == "1"))
}

func (a *App) updateTicket(w http.ResponseWriter, r *http.Request) {
	id, ok := idParam(r)
	if !ok {
		writeErr(w, 404, "arıza bulunamadı", "not_found")
		return
	}
	var in struct{ Status, Note, Assign string }
	if !readJSON(w, r, &in) {
		return
	}
	if _, ok := Statuses[in.Status]; in.Status != "" && !ok {
		writeErr(w, 400, "geçersiz durum")
		return
	}
	note, ok := clean(in.Note, 500)
	if !ok {
		writeErr(w, 400, "not en fazla 500 karakter olabilir")
		return
	}
	if in.Status == "" && note == "" && in.Assign == "" {
		writeErr(w, 400, "durum, not veya atama gerekli")
		return
	}
	upd := TicketUpdate{Status: in.Status, Note: note}
	if !a.resolveAssign(w, r, in.Assign, &upd) {
		return
	}
	a.applyTicketUpdate(w, r, id, upd)
}

// resolveAssign atama isteğini çözer: "me", "none" veya bir ekip üyesinin numarası.
// Başkasına iş vermek sadece birim amiri ve yöneticinin yetkisindedir.
func (a *App) resolveAssign(w http.ResponseWriter, r *http.Request, assign string, upd *TicketUpdate) bool {
	me := userFrom(r)
	switch assign {
	case "", "me", "none":
		upd.Assign = assign
		return true
	}
	uid, err := strconv.Atoi(assign)
	if err != nil || uid <= 0 {
		writeErr(w, 400, "geçersiz atama")
		return false
	}
	if uid == me.ID {
		upd.Assign = "me"
		return true
	}
	if !me.CanManage() {
		writeErr(w, 403, "işi başkasına sadece birim amiri veya yönetici atayabilir", "forbidden")
		return false
	}
	target, err := a.store.UserByID(r.Context(), uid)
	if err != nil || !target.IsStaff() || !target.Verified {
		writeErr(w, 400, "iş sadece teknik ekipten birine atanabilir")
		return false
	}
	upd.Assign, upd.Assignee = "user", target
	return true
}

func (a *App) applyTicketUpdate(w http.ResponseWriter, r *http.Request, id int, upd TicketUpdate) {
	me := userFrom(r)
	before, err := a.store.TicketByID(r.Context(), id)
	if isNotFound(err) {
		writeErr(w, 404, "arıza bulunamadı", "not_found")
		return
	}
	t, err := a.store.UpdateTicket(r.Context(), id, me, upd)
	switch {
	case errors.Is(err, ErrNeedReport):
		writeErr(w, 409, err.Error(), "report_required")
		return
	case isNotFound(err):
		writeErr(w, 404, "arıza bulunamadı", "not_found")
		return
	case err != nil:
		slog.Error("güncelleme", "id", id, "err", err)
		writeErr(w, 500, "güncellenemedi")
		return
	}
	typ := "updated"
	if t.AssigneeID != 0 && t.AssigneeID != before.AssigneeID {
		typ = "assigned" // panel, iş kendisine verilen kişiye ayrıca haber verir
		if t.AssigneeID != me.ID && a.mailer != nil {
			go a.sendAssignedMail(t, me, upd.Note)
		}
	}
	a.hub.Publish(ticketEvent(typ, t, me.ID))
	writeJSON(w, 200, present(me, t, false))
}

// saveReport iş yapım tutanağını kaydeder ve arızayı çözüldü olarak kapatır.
func (a *App) saveReport(w http.ResponseWriter, r *http.Request) {
	id, ok := idParam(r)
	if !ok {
		writeErr(w, 404, "arıza bulunamadı", "not_found")
		return
	}
	var in struct {
		DoneAt      string     `json:"done_at"`
		AfterHours  bool       `json:"after_hours"`
		WorkType    string     `json:"work_type"`
		MaintKind   string     `json:"maint_kind"`
		Chronic     bool       `json:"chronic"`
		ChronicNote string     `json:"chronic_note"`
		WorkDone    string     `json:"work_done"`
		Materials   []Material `json:"materials"`
		Note        string     `json:"note"`
		Nature      string     `json:"nature"` // iş talep niteliği; öğrenci seçmez, ekip belirler
	}
	if !readJSON(w, r, &in) {
		return
	}
	t, err := a.store.TicketByID(r.Context(), id)
	if err != nil {
		writeErr(w, 404, "arıza bulunamadı", "not_found")
		return
	}
	rep, errs := validateReport(in.DoneAt, in.WorkType, in.MaintKind, in.ChronicNote, in.WorkDone, in.Materials, t.CreatedAt, time.Now())
	if _, ok := Natures[in.Nature]; in.Nature != "" && !ok {
		errs = append(errs, "iş talep niteliği")
	}
	if len(errs) > 0 {
		writeErr(w, 400, "eksik veya hatalı alan: "+strings.Join(errs, ", "), "invalid")
		return
	}
	note, ok := clean(in.Note, 500)
	if !ok {
		writeErr(w, 400, "not en fazla 500 karakter olabilir")
		return
	}
	me := userFrom(r)
	rep.AfterHours, rep.Chronic = in.AfterHours, in.Chronic
	if !rep.Chronic {
		rep.ChronicNote = ""
	}
	rep.ByID, rep.ByName, rep.ByTitle, rep.FilledAt = me.ID, me.Name, me.Title, time.Now().UTC()
	a.applyTicketUpdate(w, r, id, TicketUpdate{Report: &rep, Note: note, Nature: in.Nature})
}

// validateReport tutanak alanlarını denetler; hatalı alanların adlarını döner.
func validateReport(doneAt, workType, maintKind, chronicNote, workDone string, mats []Material, created, now time.Time) (WorkReport, []string) {
	var rep WorkReport
	var errs []string
	at, err := time.ParseInLocation("2006-01-02T15:04", strings.TrimSpace(doneAt), campusTZ)
	if err != nil {
		at, err = time.Parse(time.RFC3339, strings.TrimSpace(doneAt))
	}
	// Saat kaymalarına karşı küçük pay: bildirimden en fazla 1 saat önce, şimdiden en fazla 10 dakika sonra.
	if err != nil || at.Before(created.Add(-time.Hour)) || at.After(now.Add(10*time.Minute)) {
		errs = append(errs, "iş yapım tarihi")
	} else {
		rep.DoneAt = at.UTC()
	}
	if _, ok := WorkTypes[workType]; !ok {
		errs = append(errs, "yapılan işin niteliği")
	}
	rep.WorkType = workType
	if workType == "bakim" {
		if _, ok := MaintKinds[maintKind]; !ok {
			errs = append(errs, "bakım türü")
		}
		rep.MaintKind = maintKind
	}
	var ok bool
	if rep.ChronicNote, ok = clean(chronicNote, 500); !ok {
		errs = append(errs, "kronik iş açıklaması")
	}
	if rep.WorkDone, ok = clean(workDone, 3000); !ok || rep.WorkDone == "" {
		errs = append(errs, "yapılan iş")
	}
	if len(mats) > MaxMaterials {
		errs = append(errs, "malzeme listesi (en fazla 30 satır)")
	}
	rep.Materials = []Material{}
	for _, m := range mats {
		name, ok1 := clean(m.Name, 120)
		unit, ok2 := clean(m.Unit, 20)
		if name == "" && unit == "" && m.Qty == 0 {
			continue // boş satır
		}
		if name == "" || !ok1 || !ok2 || m.Qty <= 0 || m.Qty > 1e6 {
			errs = append(errs, "malzeme satırı")
			break
		}
		rep.Materials = append(rep.Materials, Material{Name: name, Qty: m.Qty, Unit: unit})
	}
	return rep, errs
}

// listStaff atama menüsü için ekip üyeleri, uzmanlıkları ve üzerlerindeki açık iş sayısı.
func (a *App) listStaff(w http.ResponseWriter, r *http.Request) {
	us, err1 := a.store.ListUsers(r.Context())
	load, err2 := a.store.OpenAssigned(r.Context())
	if err1 != nil || err2 != nil {
		writeErr(w, 500, "ekip listesi alınamadı")
		return
	}
	type member struct {
		ID     int      `json:"id"`
		Name   string   `json:"name"`
		Role   string   `json:"role"`
		Title  string   `json:"title"`
		Skills []string `json:"skills"`
		Open   int      `json:"open"`
	}
	out := []member{}
	for _, u := range us {
		if u.IsStaff() && u.Verified {
			out = append(out, member{u.ID, u.Name, u.Role, u.Title, nonNil(u.Skills), load[u.ID]})
		}
	}
	sort.Slice(out, func(i, j int) bool { return strings.ToLower(out[i].Name) < strings.ToLower(out[j].Name) })
	writeJSON(w, 200, out)
}

func nonNil(s []string) []string {
	if s == nil {
		return []string{}
	}
	return s
}

func (a *App) uploadPhoto(w http.ResponseWriter, r *http.Request) {
	id, ok := idParam(r)
	if !ok {
		writeErr(w, 404, "arıza bulunamadı", "not_found")
		return
	}
	u := userFrom(r)
	t, ok := a.visibleTicket(w, r, id)
	if !ok {
		return
	}
	if len(t.Photos) >= MaxPhotosPerTicket {
		writeErr(w, 400, ErrPhotoLimit.Error(), "photo_limit")
		return
	}
	if ok, wait := a.limits.Photos.Allow(itoaInt(u.ID)); !ok {
		tooMany(w, wait, "çok fazla fotoğraf yükledin, biraz sonra tekrar dene")
		return
	}
	r.Body = http.MaxBytesReader(w, r.Body, maxPhotoBytes+(1<<20))
	file, _, err := r.FormFile("photo")
	if err != nil {
		var mbe *http.MaxBytesError
		if errors.As(err, &mbe) {
			writeErr(w, 413, ErrPhotoTooBig.Error(), "photo_too_big")
			return
		}
		writeErr(w, 400, "fotoğraf bulunamadı", "invalid")
		return
	}
	defer file.Close()
	raw, err := io.ReadAll(io.LimitReader(file, maxPhotoBytes+1))
	if err != nil {
		writeErr(w, 400, "fotoğraf okunamadı", "invalid")
		return
	}
	data, pw, ph, err := ProcessPhoto(raw)
	if err != nil {
		code := 400
		if errors.Is(err, ErrPhotoTooBig) {
			code = 413
		}
		writeErr(w, code, err.Error(), "photo_invalid")
		return
	}
	ref, err := a.store.AddPhoto(r.Context(), Photo{PhotoRef: PhotoRef{Width: pw, Height: ph}, TicketID: id,
		ContentType: "image/jpeg", Data: data}, u)
	if errors.Is(err, ErrPhotoLimit) {
		writeErr(w, 400, err.Error(), "photo_limit")
		return
	} else if err != nil {
		slog.Error("fotoğraf kaydı", "err", err)
		writeErr(w, 500, "fotoğraf kaydedilemedi")
		return
	}
	a.hub.Publish(ticketEvent("updated", t, u.ID))
	writeJSON(w, 201, ref)
}

func (a *App) getPhoto(w http.ResponseWriter, r *http.Request) {
	id, ok := idParam(r)
	if !ok {
		writeErr(w, 404, "fotoğraf bulunamadı", "not_found")
		return
	}
	p, err := a.store.Photo(r.Context(), id)
	if err != nil {
		writeErr(w, 404, "fotoğraf bulunamadı", "not_found")
		return
	}
	if _, ok := a.visibleTicket(w, r, p.TicketID); !ok {
		return
	}
	w.Header().Set("Content-Type", p.ContentType)
	w.Header().Set("Content-Length", strconv.Itoa(len(p.Data)))
	w.Header().Set("Cache-Control", "private, max-age=31536000, immutable") // içerik hiç değişmez
	w.Header().Set("Content-Disposition", "inline")
	_, _ = w.Write(p.Data)
}

func (a *App) stats(w http.ResponseWriter, r *http.Request) {
	st, err := a.store.Stats(r.Context())
	if err != nil {
		writeErr(w, 500, "istatistikler alınamadı")
		return
	}
	writeJSON(w, 200, st)
}

func (a *App) reports(w http.ResponseWriter, r *http.Request) {
	days, err := strconv.Atoi(r.URL.Query().Get("days"))
	if err != nil || days < 7 || days > 90 {
		days = 14
	}
	ts, err1 := a.store.AllTickets(r.Context())
	us, err2 := a.store.ListUsers(r.Context())
	if err1 != nil || err2 != nil {
		writeErr(w, 500, "rapor hazırlanamadı")
		return
	}
	writeJSON(w, 200, BuildReport(ts, us, days, time.Now()))
}

func (a *App) listUsers(w http.ResponseWriter, r *http.Request) {
	us, err := a.store.ListUsers(r.Context())
	if err != nil {
		writeErr(w, 500, "kullanıcılar alınamadı")
		return
	}
	for i := range us {
		us[i].Skills = nonNil(us[i].Skills)
	}
	writeJSON(w, 200, us)
}

// updateUser yöneticinin bir kullanıcının rolünü, unvanını ve uzmanlık alanlarını değiştirmesi.
func (a *App) updateUser(w http.ResponseWriter, r *http.Request) {
	id, ok := idParam(r)
	if !ok {
		writeErr(w, 404, "kullanıcı bulunamadı", "not_found")
		return
	}
	var in struct {
		Role   *string   `json:"role"`
		Title  *string   `json:"title"`
		Skills *[]string `json:"skills"`
	}
	if !readJSON(w, r, &in) {
		return
	}
	u, err := a.store.UserByID(r.Context(), id)
	if err != nil {
		writeErr(w, 404, "kullanıcı bulunamadı", "not_found")
		return
	}
	if in.Role != nil {
		if !Roles[*in.Role] {
			writeErr(w, 400, "geçersiz rol")
			return
		}
		if id == userFrom(r).ID && *in.Role != RoleAdmin {
			writeErr(w, 400, "kendi yönetici yetkini kaldıramazsın")
			return
		}
	}
	title, skills := u.Title, u.Skills
	if in.Title != nil {
		var ok bool
		if title, ok = clean(*in.Title, 80); !ok {
			writeErr(w, 400, "unvan en fazla 80 karakter olabilir")
			return
		}
	}
	if in.Skills != nil {
		skills = []string{}
		seen := map[string]bool{}
		for _, s := range *in.Skills {
			if _, ok := Categories[s]; !ok {
				writeErr(w, 400, "geçersiz uzmanlık alanı")
				return
			}
			if !seen[s] {
				seen[s] = true
				skills = append(skills, s)
			}
		}
	}
	if in.Role != nil && *in.Role != u.Role {
		slog.Warn("güvenlik: rol değişti", "yapan", userFrom(r).Email, "kisi", u.Email, "eski", u.Role, "yeni", *in.Role)
		if u, err = a.store.SetRole(r.Context(), id, *in.Role); err != nil {
			writeErr(w, 500, "kaydedilemedi")
			return
		}
	}
	if in.Title != nil || in.Skills != nil {
		if u, err = a.store.SetProfile(r.Context(), id, title, skills); err != nil {
			writeErr(w, 500, "kaydedilemedi")
			return
		}
	}
	u.Skills = nonNil(u.Skills)
	writeJSON(w, 200, u)
}

// sendAssignedMail, işi başkasına atanan personele e-postayla haber verir (panel açık olmasa da görsün).
func (a *App) sendAssignedMail(t Ticket, by User, note string) {
	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()
	to, err := a.store.UserByID(ctx, t.AssigneeID)
	if err != nil {
		return
	}
	link := strings.TrimRight(a.frontendOrigin, "/") + "/ariza/" + strconv.Itoa(t.ID) + "/"
	m := assignedMail(strings.Fields(to.Name + " ")[0], by.Name, t, note, link)
	m.To = to.Email
	if err := a.mailer.Send(ctx, m); err != nil {
		slog.Error("atama e-postası gönderilemedi", "to", to.Email, "ticket", t.Code, "err", err)
		return
	}
	slog.Info("atama e-postası gönderildi", "to", to.Email, "ticket", t.Code)
}
