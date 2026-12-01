package main

import (
	"encoding/json"
	"fmt"
	"net/http"
	"sync"
	"time"
)

// Hub, teknik ekip paneline canlı olay (Server-Sent Events) yayar.
type Hub struct {
	mu   sync.Mutex
	subs map[chan []byte]struct{}
	done chan struct{}
	once sync.Once
}

func NewHub() *Hub { return &Hub{subs: map[chan []byte]struct{}{}, done: make(chan struct{})} }

// CloseAll sunucu kapanırken açık akışları sonlandırır.
func (h *Hub) CloseAll() { h.once.Do(func() { close(h.done) }) }

type Event struct {
	Type       string `json:"type"` // "created" | "updated" | "assigned"
	TicketID   int    `json:"ticket_id"`
	Code       string `json:"code"`
	Title      string `json:"title"`
	Status     string `json:"status"`
	Priority   string `json:"priority"`
	AssigneeID int    `json:"assignee_id,omitempty"`
	ByID       int    `json:"by_id,omitempty"`
}

func ticketEvent(typ string, t Ticket, by int) Event {
	return Event{Type: typ, TicketID: t.ID, Code: t.Code, Title: t.Title, Status: t.Status, Priority: t.Priority,
		AssigneeID: t.AssigneeID, ByID: by}
}

func (h *Hub) Publish(e Event) {
	b, _ := json.Marshal(e)
	h.mu.Lock()
	defer h.mu.Unlock()
	for ch := range h.subs {
		select {
		case ch <- b:
		default: // yavaş istemci; olayı atla, panel bir sonraki olayda tazelenir
		}
	}
}

func (h *Hub) subscribe() chan []byte {
	ch := make(chan []byte, 16)
	h.mu.Lock()
	h.subs[ch] = struct{}{}
	h.mu.Unlock()
	return ch
}

func (h *Hub) unsubscribe(ch chan []byte) {
	h.mu.Lock()
	delete(h.subs, ch)
	h.mu.Unlock()
}

// ServeSSE bağlantıyı açık tutar ve her olayı "ticket" olarak gönderir.
func (h *Hub) ServeSSE(w http.ResponseWriter, r *http.Request) {
	fl, ok := w.(http.Flusher)
	if !ok {
		http.Error(w, "akış desteklenmiyor", http.StatusInternalServerError)
		return
	}
	w.Header().Set("Content-Type", "text/event-stream")
	w.Header().Set("Cache-Control", "no-cache")
	w.Header().Set("Connection", "keep-alive")
	w.Header().Set("X-Accel-Buffering", "no")
	fmt.Fprint(w, "retry: 3000\n: bağlandı\n\n")
	fl.Flush()

	ch := h.subscribe()
	defer h.unsubscribe(ch)
	ping := time.NewTicker(25 * time.Second)
	defer ping.Stop()
	for {
		select {
		case <-r.Context().Done():
			return
		case <-h.done:
			return
		case b := <-ch:
			fmt.Fprintf(w, "event: ticket\ndata: %s\n\n", b)
			fl.Flush()
		case <-ping.C:
			fmt.Fprint(w, ": ping\n\n")
			fl.Flush()
		}
	}
}
