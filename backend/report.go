package main

import (
	"sort"
	"strings"
	"time"
)

// Rapor zamanları kampüsün saat diliminde (UTC+3) gruplanır.
var campusTZ = time.FixedZone("TRT", 3*3600)

type Count struct {
	Key   string `json:"key"`
	Count int    `json:"count"`
}

type DayCount struct {
	Date     string `json:"date"` // 2026-10-23
	Created  int    `json:"created"`
	Resolved int    `json:"resolved"`
}

type StaffStat struct {
	ID       int     `json:"id"`
	Name     string  `json:"name"`
	Title    string  `json:"title"`
	Open     int     `json:"open"`
	Resolved int     `json:"resolved"`
	AvgHours float64 `json:"avg_hours"` // atandığı ve çözülen işlerde ortalama çözüm süresi
	Reports  int     `json:"reports"`   // doldurduğu iş yapım tutanağı sayısı
	sum      float64
}

// MaterialSum raporlama dönemindeki tutanaklarda kullanılan malzemenin toplamı.
type MaterialSum struct {
	Name string  `json:"name"`
	Unit string  `json:"unit"`
	Qty  float64 `json:"qty"`
	Uses int     `json:"uses"`
}

type Report struct {
	Totals          Stats       `json:"totals"`
	Total           int         `json:"total"`
	Unassigned      int         `json:"unassigned"`
	OpenOver48h     int         `json:"open_over_48h"`
	AvgResolveHours float64     `json:"avg_resolve_hours"`
	ByCategory      []Count     `json:"by_category"`
	ByBuilding      []Count     `json:"by_building"`
	Daily           []DayCount  `json:"daily"`
	Staff           []StaffStat `json:"staff"`
	// Tutanaklardan (dönem içinde yapılan işler)
	ByWorkType []Count       `json:"by_work_type"`
	Materials  []MaterialSum `json:"materials"`
	AfterHours int           `json:"after_hours"`
	Chronic    int           `json:"chronic"`
	ByNature   []Count       `json:"by_nature"`
}

func sortedCounts(m map[string]int) []Count {
	out := make([]Count, 0, len(m))
	for k, v := range m {
		out = append(out, Count{k, v})
	}
	sort.Slice(out, func(i, j int) bool {
		if out[i].Count != out[j].Count {
			return out[i].Count > out[j].Count
		}
		return out[i].Key < out[j].Key
	})
	return out
}

// BuildReport son `days` günün özetini çıkarır.
func BuildReport(tickets []Ticket, users []User, days int, now time.Time) Report {
	r := Report{}
	cat, bld := map[string]int{}, map[string]int{}
	staff := map[int]*StaffStat{}
	for _, u := range users {
		if u.IsStaff() {
			staff[u.ID] = &StaffStat{ID: u.ID, Name: u.Name, Title: u.Title}
		}
	}
	today := now.In(campusTZ)
	start := time.Date(today.Year(), today.Month(), today.Day(), 0, 0, 0, 0, campusTZ).AddDate(0, 0, -(days - 1))
	daily := make([]DayCount, days)
	idx := map[string]int{}
	for i := range daily {
		d := start.AddDate(0, 0, i).Format("2006-01-02")
		daily[i].Date = d
		idx[d] = i
	}

	var resolveSum float64
	var resolved int
	work, nature := map[string]int{}, map[string]int{}
	mats := map[string]*MaterialSum{}
	for _, t := range tickets {
		r.Total++
		cat[t.Category]++
		if t.Nature == "" {
			t.Nature = DefaultNature
		}
		nature[t.Nature]++
		if rp := t.Report; rp != nil && !rp.DoneAt.Before(start) {
			work[rp.WorkType]++
			if rp.AfterHours {
				r.AfterHours++
			}
			if rp.Chronic {
				r.Chronic++
			}
			if st, ok := staff[rp.ByID]; ok {
				st.Reports++
			}
			for _, m := range rp.Materials {
				key := strings.ToLower(strings.TrimSpace(m.Name)) + "|" + strings.ToLower(strings.TrimSpace(m.Unit))
				ms := mats[key]
				if ms == nil {
					ms = &MaterialSum{Name: m.Name, Unit: m.Unit}
					mats[key] = ms
				}
				ms.Qty += m.Qty
				ms.Uses++
			}
		}
		bld[t.Building]++
		switch t.Status {
		case StatusNew:
			r.Totals.New++
		case StatusProgress:
			r.Totals.Progress++
		case StatusDone:
			r.Totals.Done++
		}
		open := t.Status != StatusDone
		if open && t.Priority == "acil" {
			r.Totals.Urgent++
		}
		if open && t.AssigneeID == 0 {
			r.Unassigned++
		}
		if open && now.Sub(t.CreatedAt) > 48*time.Hour {
			r.OpenOver48h++
		}
		if i, ok := idx[t.CreatedAt.In(campusTZ).Format("2006-01-02")]; ok {
			daily[i].Created++
		}
		if t.ResolvedAt != nil {
			resolveSum += t.ResolvedAt.Sub(t.CreatedAt).Hours()
			resolved++
			if i, ok := idx[t.ResolvedAt.In(campusTZ).Format("2006-01-02")]; ok {
				daily[i].Resolved++
			}
		}
		if st, ok := staff[t.AssigneeID]; ok {
			if open {
				st.Open++
			} else {
				st.Resolved++
				if t.ResolvedAt != nil {
					st.sum += t.ResolvedAt.Sub(t.CreatedAt).Hours()
				}
			}
		}
	}
	if resolved > 0 {
		r.AvgResolveHours = resolveSum / float64(resolved)
	}
	r.ByCategory = sortedCounts(cat)
	r.ByBuilding = sortedCounts(bld)
	r.Daily = daily
	for _, st := range staff {
		if st.Resolved > 0 {
			st.AvgHours = st.sum / float64(st.Resolved)
		}
		r.Staff = append(r.Staff, *st)
	}
	r.ByWorkType = sortedCounts(work)
	r.ByNature = sortedCounts(nature)
	r.Materials = []MaterialSum{}
	for _, m := range mats {
		r.Materials = append(r.Materials, *m)
	}
	sort.Slice(r.Materials, func(i, j int) bool {
		if r.Materials[i].Uses != r.Materials[j].Uses {
			return r.Materials[i].Uses > r.Materials[j].Uses
		}
		return r.Materials[i].Name < r.Materials[j].Name
	})
	if len(r.Materials) > 15 {
		r.Materials = r.Materials[:15]
	}
	sort.Slice(r.Staff, func(i, j int) bool {
		if r.Staff[i].Resolved != r.Staff[j].Resolved {
			return r.Staff[i].Resolved > r.Staff[j].Resolved
		}
		return r.Staff[i].Name < r.Staff[j].Name
	})
	return r
}

// PublicStats giriş yapmadan görülebilen, kişisel bilgi içermeyen özet (tanıtım sayfası için).
type PublicStats struct {
	Total           int     `json:"total"`
	Open            int     `json:"open"`
	Resolved        int     `json:"resolved"`
	Resolved30d     int     `json:"resolved_30d"`
	AvgResolveHours float64 `json:"avg_resolve_hours"`
}

func BuildPublicStats(tickets []Ticket, now time.Time) PublicStats {
	var p PublicStats
	var sum float64
	for _, t := range tickets {
		p.Total++
		if t.Status != StatusDone {
			p.Open++
			continue
		}
		p.Resolved++
		if t.ResolvedAt != nil {
			sum += t.ResolvedAt.Sub(t.CreatedAt).Hours()
			if now.Sub(*t.ResolvedAt) <= 30*24*time.Hour {
				p.Resolved30d++
			}
		}
	}
	if p.Resolved > 0 {
		p.AvgResolveHours = sum / float64(p.Resolved)
	}
	return p
}
