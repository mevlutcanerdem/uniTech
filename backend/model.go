package main

import (
	"errors"
	"fmt"
	"time"
)

// Roller
const (
	RoleStudent    = "student"
	RoleStaff      = "staff"
	RoleSupervisor = "supervisor" // birim amiri: işi personele atar, tutanakları denetler
	RoleAdmin      = "admin"
)

// Arıza durumları
const (
	StatusNew      = "yeni"
	StatusProgress = "islemde"
	StatusDone     = "cozuldu"
)

// Doğrulama kodu amaçları
const (
	PurposeVerify = "verify"
	PurposeReset  = "reset"
)

const MaxPhotosPerTicket = 3

var (
	Categories = map[string]string{
		"elektrik":   "Elektrik",
		"bilgisayar": "Bilgisayar / Projeksiyon",
		"internet":   "İnternet / Wi-Fi",
		"tesisat":    "Su / Tesisat",
		"iklim":      "Isıtma / Klima",
		"kapi":       "Kapı / Mobilya",
		"temizlik":   "Temizlik",
		"diger":      "Diğer",
	}
	Priorities = map[string]string{"dusuk": "Düşük", "orta": "Orta", "acil": "Acil"}
	Statuses   = map[string]string{StatusNew: "Yeni", StatusProgress: "İşlemde", StatusDone: "Çözüldü"}
	Roles      = map[string]bool{RoleStudent: true, RoleStaff: true, RoleSupervisor: true, RoleAdmin: true}

	// İş Talep Formu (AGÜ.502.08.FRM.02) seçenekleri.
	Natures    = map[string]string{"imalat": "İmalat", "ariza": "Arıza", "montaj": "Montaj", "onleyici": "Önleyici bakım"}
	WorkTypes  = map[string]string{"ariza": "Arıza", "montaj": "Montaj", "bakim": "Bakım-onarım", "olcme": "Ölçme-raporlama", "tasarim": "Tasarım"}
	MaintKinds = map[string]string{"periyodik": "Periyodik bakım", "duzeltici": "Düzeltici faaliyet", "iyilestirici": "İyileştirici faaliyet"}
)

const (
	MaxMaterials  = 30
	SimilarWindow = 90 * 24 * time.Hour // kronik arıza uyarısı için geriye bakılan süre
	DefaultNature = "ariza"
)

var priorityRank = map[string]int{"acil": 0, "orta": 1, "dusuk": 2}

// ticketCode öğrenciye verilen takip numarası: AGU-2026-00042
func ticketCode(year, id int) string { return fmt.Sprintf("AGU-%d-%05d", year, id) }

var (
	ErrNotFound    = errors.New("bulunamadı")
	ErrEmailTaken  = errors.New("bu e-posta ile zaten bir hesap var")
	ErrPhotoLimit  = errors.New("bir arızaya en fazla 3 fotoğraf eklenebilir")
	ErrCodeInvalid = errors.New("kod hatalı veya süresi dolmuş")
	ErrNeedReport  = errors.New("arızayı kapatmadan önce iş yapım tutanağını doldur")
)

type User struct {
	ID           int       `json:"id"`
	Name         string    `json:"name"`
	Email        string    `json:"email"`
	PassHash     string    `json:"-"`
	Role         string    `json:"role"`
	Verified     bool      `json:"verified"`
	TokenVersion int       `json:"-"`
	CreatedAt    time.Time `json:"created_at"`
	// Title ekip üyesinin unvanı (ör. "Elektrik teknisyeni"); Skills uzman olduğu arıza türleri.
	Title  string   `json:"title"`
	Skills []string `json:"skills"`
}

// IsStaff teknik ekip paneline erişebilen roller.
func (u User) IsStaff() bool {
	return u.Role == RoleStaff || u.Role == RoleSupervisor || u.Role == RoleAdmin
}

// CanManage işi başkasına atayabilen ve resmî formdaki tam bilgileri görebilen roller.
func (u User) CanManage() bool { return u.Role == RoleSupervisor || u.Role == RoleAdmin }

type HistoryEntry struct {
	At     time.Time `json:"at"`
	ByID   int       `json:"by_id"`
	ByName string    `json:"by_name"`
	Status string    `json:"status,omitempty"`
	Note   string    `json:"note,omitempty"`
	// Action sistem olayları için: "created", "assigned", "unassigned", "photo", "report".
	Action string `json:"action,omitempty"`
	// Target atama olaylarında işin verildiği kişi (kendine aldıysa ByID ile aynıdır).
	TargetID   int    `json:"target_id,omitempty"`
	TargetName string `json:"target_name,omitempty"`
}

// Material iş yapım tutanağındaki "Kullanılan malzeme" satırı.
type Material struct {
	Name string  `json:"name"`
	Qty  float64 `json:"qty"`
	Unit string  `json:"unit"`
}

// WorkReport, İş Talep Formu'nun "İş Yapım Tutanağı" bölümü. İşi yapan personel doldurur.
type WorkReport struct {
	DoneAt      time.Time  `json:"done_at"`     // iş yapım tarihi ve saati
	AfterHours  bool       `json:"after_hours"` // mesai dışı
	WorkType    string     `json:"work_type"`
	MaintKind   string     `json:"maint_kind,omitempty"` // sadece bakım-onarımda
	Chronic     bool       `json:"chronic"`
	ChronicNote string     `json:"chronic_note,omitempty"`
	WorkDone    string     `json:"work_done"`
	Materials   []Material `json:"materials"`
	ByID        int        `json:"by_id"`
	ByName      string     `json:"by_name"`
	ByTitle     string     `json:"by_title,omitempty"`
	FilledAt    time.Time  `json:"filled_at"`
}

type PhotoRef struct {
	ID     int `json:"id"`
	Width  int `json:"width"`
	Height int `json:"height"`
}

type Photo struct {
	PhotoRef
	TicketID    int
	UploaderID  int
	ContentType string
	Data        []byte
	CreatedAt   time.Time
}

type Ticket struct {
	ID            int            `json:"id"`
	Code          string         `json:"code"`
	Category      string         `json:"category"`
	Nature        string         `json:"nature"`         // iş talep niteliği
	RequesterUnit string         `json:"requester_unit"` // talep eden kişinin birimi / unvanı
	Building      string         `json:"building"`
	Room          string         `json:"room"`
	Title         string         `json:"title"`
	Description   string         `json:"description"`
	Priority      string         `json:"priority"`
	Status        string         `json:"status"`
	ReporterID    int            `json:"reporter_id"`
	ReporterName  string         `json:"reporter_name"`
	ReporterEmail string         `json:"reporter_email"`
	AssigneeID    int            `json:"assignee_id,omitempty"`
	AssigneeName  string         `json:"assignee_name,omitempty"`
	CreatedAt     time.Time      `json:"created_at"`
	UpdatedAt     time.Time      `json:"updated_at"`
	ResolvedAt    *time.Time     `json:"resolved_at,omitempty"`
	PhotoCount    int            `json:"photo_count"`
	Photos        []PhotoRef     `json:"photos,omitempty"`
	History       []HistoryEntry `json:"history,omitempty"`
	Report        *WorkReport    `json:"report,omitempty"`
	// Similar aynı yerde son 90 günde açılmış aynı türden arızalar (sadece ekip detayında dolu).
	Similar []SimilarRef `json:"similar,omitempty"`
}

type SimilarRef struct {
	ID        int       `json:"id"`
	Code      string    `json:"code"`
	Title     string    `json:"title"`
	Status    string    `json:"status"`
	CreatedAt time.Time `json:"created_at"`
}

// TicketUpdate ekip üyesinin bir arızada yaptığı değişiklik.
type TicketUpdate struct {
	Status string
	Note   string
	// Assign: "" (değiştirme), "me", "none" veya "user" (Assignee'ye ver).
	Assign   string
	Assignee User
	// Report doluysa tutanak kaydedilir ve arıza çözüldü olarak kapanır.
	Report *WorkReport
	// Nature boş değilse iş talep niteliği düzeltilir (ekip tutanakta belirler).
	Nature string
}

// AuthCode e-posta doğrulama veya şifre sıfırlama için gönderilen tek kullanımlık kod.
type AuthCode struct {
	UserID    int
	Purpose   string
	CodeHash  string
	ExpiresAt time.Time
	Attempts  int
	SentAt    time.Time
}

type TicketFilter struct {
	ReporterID int    // 0 = hepsi
	Status     string // "", "hepsi", "acik" veya durum kodu
	Category   string
	Query      string
	AssigneeID int  // 0 = hepsi
	Unassigned bool // sadece kimsenin üstlenmedikleri
	Limit      int
}

type Stats struct {
	New      int `json:"yeni"`
	Progress int `json:"islemde"`
	Done     int `json:"cozuldu"`
	Urgent   int `json:"acil_acik"`
}
