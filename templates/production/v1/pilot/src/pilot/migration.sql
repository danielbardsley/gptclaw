CREATE TABLE pilot.sessions (
    digest text PRIMARY KEY,
    account text NOT NULL,
    expires timestamptz NOT NULL
);
CREATE TABLE pilot.requests (
    id uuid PRIMARY KEY,
    account text NOT NULL,
    subject text NOT NULL CHECK (length(subject) BETWEEN 1 AND 160),
    recipient_digest text NOT NULL,
    created timestamptz NOT NULL DEFAULT now(),
    state text NOT NULL CHECK (state IN
        ('reserved','captured','accepted','unknown','suppressed','off'))
);
CREATE INDEX receipt_quota ON pilot.requests (recipient_digest, created);
CREATE TABLE pilot.suppressions (
    recipient_digest text PRIMARY KEY
);
-- upgrade
ALTER TABLE pilot.requests ADD COLUMN provider_id text;
CREATE TABLE pilot.secret_generations (
    generation int PRIMARY KEY,
    complete boolean NOT NULL
);
