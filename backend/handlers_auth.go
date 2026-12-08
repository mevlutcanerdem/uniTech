package main

import (
	"context"
	"errors"
	"log/slog"
	"net/http"
	"strings"
	"time"
	"unicode"
	"unicode/utf8"
)

type authResp struct {
	Token string `json:"token"`
	User  User   `json:"user"`
	// Kayıtta: doğrulama gerekiyorsa ve kod gönderildiyse.
	VerificationRequired bool `json:"verification_required,omitempty"`
	CodeSent             bool `json:"code_sent,omitempty"`
	// Geçici şifreyle girişte: kullanıcı hemen yeni şifre belirlemeli; izin ChangeToken'dadır.
	MustChangePassword bool   `json:"must_change_password,omitempty"`
	ChangeToken        string `json:"change_token,omitempty"`
}

func validPassword(pw string) bool {
	n := utf8.RuneCountInString(pw)
	return n >= 8 && n <= 128
}

// weakPassword şifre kurallarına uymuyorsa kullanıcıya gösterilecek nedeni döner, uyuyorsa "".
// Kurallar: 8-128 karakter, en az bir harf ve bir rakam, çok bilinen şifreler ve e-posta/ad ile aynı olmamalı.
func weakPassword(pw, email, name string) string {
	if !validPassword(pw) {
		return "şifre en az 8 karakter olmalı"
	}
	var letter, digit bool
	for _, r := range pw {
		switch {
		case unicode.IsLetter(r):
			letter = true
		case unicode.IsDigit(r):
			digit = true
		}
	}
	if !letter || !digit {
		return "şifre en az bir harf ve bir rakam içermeli"
	}
	low := strings.ToLower(pw)
	if commonPasswords[low] {
		return "bu şifre çok yaygın ve kolay tahmin edilir, başka bir şifre seç"
	}
	local := strings.ToLower(strings.SplitN(email, "@", 2)[0])
	// Türkçe harfleri sadeleştir (Yılmaz ~ yilmaz) ve ayraçları at.
	fold := strings.NewReplacer(".", "", "_", "", "-", "", " ", "", "ı", "i", "i̇", "i", "ş", "s", "ğ", "g", "ü", "u", "ö", "o", "ç", "c").Replace
	for _, part := range append([]string{local}, strings.Fields(strings.ToLower(name))...) {
		if p := fold(part); len(p) >= 4 && strings.Contains(fold(low), p) {
			return "şifre adını veya e-posta adresini içermemeli"
		}
	}
	return ""
}

// commonPasswords en çok kullanılan / tahmin edilen şifrelerden kurallara (harf + rakam) uyanlar.
var commonPasswords = func() map[string]bool {
	m := map[string]bool{}
	for _, p := range strings.Fields(`password1 password12 password123 passw0rd p4ssw0rd abc12345 abcd1234 abc123456
		qwerty12 qwerty123 qwerty1234 1q2w3e4r 1q2w3e4r5t q1w2e3r4 q1w2e3r4t5 1qaz2wsx zaq12wsx a1b2c3d4 12345abc 123456abc
		12345678a 123456789a a12345678 a123456789 asd12345 asdf1234 qwe12345 qweasd123 iloveyou1 welcome1 admin123 admin1234
		letmein1 monkey123 dragon123 sifre123 sifre1234 parola123 parola1 sifrem123 deneme123 deneme1 test1234 test12345
		agu12345 agu123456 abdullahgul1 abdullahgul123 agu2024 agu2025 agu2026 kayseri38 kayseri123 kayseri38a
		galatasaray1 galatasaray1905 fenerbahce1 fenerbahce1907 besiktas1903 besiktas1 trabzonspor1 trabzon61
		turkiye123 ankara06 istanbul34 izmir35 mustafa123 mehmet123 ahmet123 ayse1234 fatma123 emre1234 can12345
		unitech123 unitech1 ogrenci123 student123 summer2026 winter2026 spring2026 autumn2026`) {
		m[p] = true
	}
	return m
}()

// sendCode yeni bir kod üretir, özetini saklar ve e-postayla gönderir.
func (a *App) sendCode(ctx context.Context, u User, purpose, lng string) error {
	if a.mailer == nil {
		return errors.New("e-posta gönderici tanımlı değil")
	}
	code, err := NewCode()
	if err != nil {
		return err
	}
	now := time.Now().UTC()
	if err := a.store.SaveCode(ctx, AuthCode{UserID: u.ID, Purpose: purpose, CodeHash: a.tokens.HashCode(u.ID, purpose, code),
		ExpiresAt: now.Add(codeTTL), SentAt: now}); err != nil {
		return err
	}
	m := codeMail(lng, purpose, strings.Fields(u.Name + " ")[0], code)
	m.To = u.Email
	sendCtx, cancel := context.WithTimeout(ctx, 20*time.Second)
	defer cancel()
	if err := a.mailer.Send(sendCtx, m); err != nil {
		slog.Error("e-posta gönderilemedi", "to", u.Email, "purpose", purpose, "err", err)
		return err
	}
	return nil
}

func (a *App) register(w http.ResponseWriter, r *http.Request) {
	if ok, wait := a.limits.RegisterIP.Allow(a.clientIP(r)); !ok {
		tooMany(w, wait, "çok fazla kayıt denemesi, biraz sonra tekrar dene")
		return
	}
	var in struct{ Name, Email, Password string }
	if !readJSON(w, r, &in) {
		return
	}
	name, ok := clean(in.Name, 80)
	if name == "" || !ok {
		writeErr(w, 400, "ad soyad gerekli (en fazla 80 karakter)")
		return
	}
	email, err := NormalizeEmail(in.Email)
	if err != nil {
		writeErr(w, 400, err.Error())
		return
	}
	if why := weakPassword(in.Password, email, name); why != "" {
		writeErr(w, 400, why, "weak_password")
		return
	}
	hash, err := HashPassword(in.Password)
	if err != nil {
		writeErr(w, 500, "şifre işlenemedi")
		return
	}
	role := RoleStudent
	if a.adminEmails[email] {
		role = RoleAdmin
	}
	u, err := a.store.CreateUser(r.Context(), User{Name: name, Email: email, PassHash: hash, Role: role, Verified: a.mailer == nil})
	if errors.Is(err, ErrEmailTaken) {
		writeErr(w, 409, err.Error(), "email_taken")
		return
	} else if err != nil {
		slog.Error("kayıt", "err", err)
		writeErr(w, 500, "hesap oluşturulamadı")
		return
	}
	resp := authResp{User: u}
	resp.Token, _ = a.tokens.Issue(u)
	if !u.Verified {
		a.limits.ResendShort.Hit(itoaInt(u.ID))
		a.limits.ResendLong.Hit(itoaInt(u.ID))
		resp.VerificationRequired = true
		resp.CodeSent = a.sendCode(r.Context(), u, PurposeVerify, lang(r)) == nil
	}
	writeJSON(w, 201, resp)
}

func (a *App) login(w http.ResponseWriter, r *http.Request) {
	var in struct{ Email, Password string }
	if !readJSON(w, r, &in) {
		return
	}
	email := strings.ToLower(strings.TrimSpace(in.Email))
	if a.limits.LoginFail.Blocked(email) {
		writeErr(w, 429, "çok fazla hatalı deneme, 15 dakika sonra tekrar dene", "rate_limited")
		return
	}
	if ok, wait := a.limits.LoginIP.Allow(a.clientIP(r)); !ok {
		tooMany(w, wait, "çok fazla giriş denemesi, biraz sonra tekrar dene")
		return
	}
	u, err := a.store.UserByEmail(r.Context(), email)
	hash := u.PassHash
	if err != nil {
		hash = dummyHash // var olmayan hesaplar için de aynı süre
	}
	temp := false
	if !CheckPassword(hash, in.Password) || err != nil {
		// Şifremi unuttum ile gönderilen geçici şifre mi?
		if err != nil || !a.useTempPassword(r.Context(), u, in.Password) {
			a.limits.LoginFail.Hit(email)
			slog.Warn("güvenlik: hatalı giriş", "email", email, "ip", a.clientIP(r))
			writeErr(w, 401, "e-posta veya şifre hatalı", "bad_credentials")
			return
		}
		temp = true
	}
	a.limits.LoginFail.Reset(email)
	// ADMIN_EMAILS'e sonradan eklenen bir adres, önceden açılmış hesapla girişte yönetici olur.
	if a.adminEmails[u.Email] && u.Role != RoleAdmin {
		slog.Warn("güvenlik: ADMIN_EMAILS ile yönetici yetkisi verildi", "email", u.Email)
		if up, err := a.store.SetRole(r.Context(), u.ID, RoleAdmin); err == nil {
			u = up
		}
	}
	tok, _ := a.tokens.Issue(u)
	resp := authResp{Token: tok, User: u}
	if temp {
		resp.MustChangePassword, resp.ChangeToken = true, a.tokens.IssueChange(u)
	}
	writeJSON(w, 200, resp)
}

func (a *App) me(w http.ResponseWriter, r *http.Request) {
	writeJSON(w, 200, userFrom(r))
}

// checkCode kodu doğrular; hatalıysa deneme sayısını artırır.
func (a *App) checkCode(ctx context.Context, u User, purpose, code string) error {
	c, err := a.store.GetCode(ctx, u.ID, purpose)
	if err != nil {
		return ErrCodeInvalid
	}
	if !a.tokens.CheckCode(c, code, time.Now()) {
		_ = a.store.IncCodeAttempts(ctx, u.ID, purpose)
		if c.Attempts+1 >= maxCodeTry {
			return errors.New("çok fazla hatalı deneme, yeni bir kod iste")
		}
		return ErrCodeInvalid
	}
	return a.store.DeleteCode(ctx, u.ID, purpose)
}

func (a *App) verify(w http.ResponseWriter, r *http.Request) {
	u := userFrom(r)
	if u.Verified {
		writeJSON(w, 200, u)
		return
	}
	var in struct{ Code string }
	if !readJSON(w, r, &in) {
		return
	}
	if err := a.checkCode(r.Context(), u, PurposeVerify, in.Code); err != nil {
		writeErr(w, 400, err.Error(), "bad_code")
		return
	}
	if err := a.store.SetVerified(r.Context(), u.ID); err != nil {
		writeErr(w, 500, "doğrulama kaydedilemedi")
		return
	}
	u.Verified = true
	writeJSON(w, 200, u)
}

func (a *App) resendVerify(w http.ResponseWriter, r *http.Request) {
	u := userFrom(r)
	if u.Verified || a.mailer == nil {
		writeJSON(w, 200, map[string]bool{"sent": false})
		return
	}
	key := itoaInt(u.ID)
	if ok, wait := a.limits.ResendShort.Allow(key); !ok {
		tooMany(w, wait, "yeni kod istemeden önce biraz bekle")
		return
	}
	if ok, wait := a.limits.ResendLong.Allow(key); !ok {
		tooMany(w, wait, "çok fazla kod istedin, bir saat sonra tekrar dene")
		return
	}
	if err := a.sendCode(r.Context(), u, PurposeVerify, lang(r)); err != nil {
		writeErr(w, 502, "kod gönderilemedi, biraz sonra tekrar dene", "mail_failed")
		return
	}
	writeJSON(w, 200, map[string]bool{"sent": true})
}

// forgot, kayıtlı adrese tek kullanımlık geçici bir şifre gönderir. Eski şifre bu sırada
// çalışmaya devam eder; böylece başkası adresini girerek kimsenin hesabını kilitleyemez.
func (a *App) forgot(w http.ResponseWriter, r *http.Request) {
	if a.mailer == nil {
		writeErr(w, 503, "şifre sıfırlama şu an kullanılamıyor, teknik destekle iletişime geç", "mail_disabled")
		return
	}
	var in struct{ Email string }
	if !readJSON(w, r, &in) {
		return
	}
	email := strings.ToLower(strings.TrimSpace(in.Email))
	if ok, wait := a.limits.ForgotIP.Allow(a.clientIP(r)); !ok {
		tooMany(w, wait, "çok fazla istek, biraz sonra tekrar dene")
		return
	}
	if ok, wait := a.limits.ForgotEmail.Allow(email); !ok {
		tooMany(w, wait, "bu adrese çok fazla istek yapıldı, bir saat sonra tekrar dene")
		return
	}
	// Hesabın var olup olmadığını belli etmemek için yanıt her durumda aynı ve hemen döner.
	if u, err := a.store.UserByEmail(r.Context(), email); err == nil {
		lng := lang(r)
		go func() {
			ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
			defer cancel()
			_ = a.sendTempPassword(ctx, u, lng)
		}()
	} else {
		slog.Info("şifremi unuttum: bu adreste hesap yok", "email", email)
	}
	writeJSON(w, 200, map[string]bool{"ok": true})
}

func (a *App) sendTempPassword(ctx context.Context, u User, lng string) error {
	temp, err := NewTempPassword()
	if err != nil {
		return err
	}
	now := time.Now().UTC()
	if err := a.store.SaveCode(ctx, AuthCode{UserID: u.ID, Purpose: PurposeReset, CodeHash: a.tokens.HashCode(u.ID, PurposeReset, temp),
		ExpiresAt: now.Add(tempPassTTL), SentAt: now}); err != nil {
		slog.Error("geçici şifre kaydedilemedi", "to", u.Email, "err", err)
		return err
	}
	m := tempPasswordMail(lng, strings.Fields(u.Name + " ")[0], temp, strings.TrimRight(a.frontendOrigin, "/")+"/giris/")
	m.To = u.Email
	sendCtx, cancel := context.WithTimeout(ctx, 20*time.Second)
	defer cancel()
	if err := a.mailer.Send(sendCtx, m); err != nil {
		slog.Error("geçici şifre gönderilemedi", "to", u.Email, "err", err)
		return err
	}
	slog.Info("geçici şifre e-postası teslim için kabul edildi", "to", u.Email, "servis", a.mailer.Kind())
	return nil
}

// useTempPassword şifre geçerli bir geçici şifreyse onu harcar (tek kullanımlık) ve true döner.
func (a *App) useTempPassword(ctx context.Context, u User, pw string) bool {
	c, err := a.store.GetCode(ctx, u.ID, PurposeReset)
	if err != nil || !a.tokens.CheckCode(c, pw, time.Now()) {
		if err == nil {
			_ = a.store.IncCodeAttempts(ctx, u.ID, PurposeReset)
		}
		return false
	}
	return a.store.DeleteCode(ctx, u.ID, PurposeReset) == nil
}

// changePassword oturumdaki kullanıcının şifresini değiştirir. Mevcut şifre ya da geçici şifreyle
// girişte verilen değiştirme izni (change_token) gerekir. Diğer tüm oturumlar kapanır.
func (a *App) changePassword(w http.ResponseWriter, r *http.Request) {
	var in struct {
		Current     string `json:"current"`
		New         string `json:"new"`
		ChangeToken string `json:"change_token"`
	}
	if !readJSON(w, r, &in) {
		return
	}
	u := userFrom(r)
	if why := weakPassword(in.New, u.Email, u.Name); why != "" {
		writeErr(w, 400, why, "weak_password")
		return
	}
	viaTemp := in.ChangeToken != "" && a.tokens.CheckChange(in.ChangeToken, u)
	if !viaTemp {
		if a.limits.LoginFail.Blocked(u.Email) {
			writeErr(w, 429, "çok fazla hatalı deneme, 15 dakika sonra tekrar dene", "rate_limited")
			return
		}
		full, err := a.store.UserByID(r.Context(), u.ID)
		if err != nil || !CheckPassword(full.PassHash, in.Current) {
			a.limits.LoginFail.Hit(u.Email)
			writeErr(w, 400, "mevcut şifre hatalı", "bad_current")
			return
		}
	}
	hash, err := HashPassword(in.New)
	if err != nil {
		writeErr(w, 500, "şifre işlenemedi")
		return
	}
	nu, err := a.store.SetPassword(r.Context(), u.ID, hash, viaTemp)
	if err != nil {
		writeErr(w, 500, "şifre kaydedilemedi")
		return
	}
	_ = a.store.DeleteCode(r.Context(), u.ID, PurposeReset)
	a.limits.LoginFail.Reset(nu.Email)
	tok, _ := a.tokens.Issue(nu)
	writeJSON(w, 200, authResp{Token: tok, User: nu})
}
