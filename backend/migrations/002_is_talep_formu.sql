-- İş Talep Formu (AGÜ.502.08.FRM.02) uyumu: talep niteliği, birim, iş yapım tutanağı,
-- birim amiri rolü, ekip unvanı / uzmanlık ve başkasına atama.

ALTER TABLE users DROP CONSTRAINT IF EXISTS users_role_check;
ALTER TABLE users ADD CONSTRAINT users_role_check CHECK (role IN ('student', 'staff', 'supervisor', 'admin'));
ALTER TABLE users ADD COLUMN title  text   NOT NULL DEFAULT '';
ALTER TABLE users ADD COLUMN skills text[] NOT NULL DEFAULT '{}';

ALTER TABLE tickets ADD COLUMN nature text NOT NULL DEFAULT 'ariza'
    CHECK (nature IN ('imalat', 'ariza', 'montaj', 'onleyici'));
ALTER TABLE tickets ADD COLUMN requester_unit text NOT NULL DEFAULT '';
-- İş yapım tutanağı ve kullanılan malzemeler tek belge olarak saklanır.
ALTER TABLE tickets ADD COLUMN report jsonb;

ALTER TABLE ticket_events ADD COLUMN target_id integer REFERENCES users (id) ON DELETE SET NULL;

-- Kronik arıza uyarısı: aynı türdeki son arızaları hızlı bulmak için.
CREATE INDEX tickets_category_created_idx ON tickets (category, created_at DESC);
-- Kişi başına açık iş sayısı.
CREATE INDEX tickets_open_assignee_idx ON tickets (assignee_id) WHERE status <> 'cozuldu';
