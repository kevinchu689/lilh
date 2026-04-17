PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY,
  telegram_id INTEGER NOT NULL UNIQUE,
  display_name TEXT,
  created_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS meals (
  id INTEGER PRIMARY KEY,
  user_id INTEGER REFERENCES users(id),
  eaten_at INTEGER NOT NULL,
  meal_type TEXT CHECK(meal_type IN('breakfast','lunch','dinner','snack')),
  description TEXT NOT NULL,
  kcal REAL,
  protein_g REAL,
  carb_g REAL,
  fat_g REAL,
  fiber_g REAL,
  source TEXT CHECK(source IN('text','photo','manual')),
  photo_id INTEGER,
  confidence REAL,
  created_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS workouts (
  id INTEGER PRIMARY KEY,
  user_id INTEGER REFERENCES users(id),
  started_at INTEGER NOT NULL,
  ended_at INTEGER,
  category TEXT CHECK(category IN('lift','cardio','mobility','sport','other')),
  rpe INTEGER CHECK(rpe BETWEEN 1 AND 10),
  notes TEXT,
  created_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS workout_sets (
  id INTEGER PRIMARY KEY,
  workout_id INTEGER REFERENCES workouts(id) ON DELETE CASCADE,
  exercise TEXT NOT NULL,
  set_index INTEGER NOT NULL,
  reps INTEGER,
  weight_kg REAL,
  rir INTEGER,
  notes TEXT
);

CREATE TABLE IF NOT EXISTS schedule_events (
  id INTEGER PRIMARY KEY,
  user_id INTEGER REFERENCES users(id),
  start_ts INTEGER NOT NULL,
  end_ts INTEGER NOT NULL,
  category TEXT,
  label TEXT NOT NULL,
  created_at INTEGER NOT NULL,
  CHECK(end_ts > start_ts)
);

CREATE TABLE IF NOT EXISTS body_photos (
  id INTEGER PRIMARY KEY,
  user_id INTEGER REFERENCES users(id),
  taken_at INTEGER NOT NULL,
  angle TEXT CHECK(angle IN('front','side','back','other')),
  blob_path TEXT NOT NULL,
  sha256 TEXT NOT NULL,
  blurred INTEGER DEFAULT 0,
  weight_kg_at_time REAL,
  created_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS whoop_daily (
  id INTEGER PRIMARY KEY,
  user_id INTEGER REFERENCES users(id),
  date TEXT NOT NULL,
  recovery_score INTEGER,
  hrv_ms REAL,
  rhr_bpm INTEGER,
  sleep_performance INTEGER,
  sleep_total_min INTEGER,
  day_strain REAL,
  kilojoules REAL,
  imported_at INTEGER NOT NULL,
  source_hash TEXT NOT NULL,
  UNIQUE(user_id, date)
);

CREATE TABLE IF NOT EXISTS inbody_snapshots (
  id INTEGER PRIMARY KEY,
  user_id INTEGER REFERENCES users(id),
  measured_at INTEGER NOT NULL,
  weight_kg REAL NOT NULL,
  body_fat_pct REAL,
  skeletal_muscle_kg REAL,
  total_body_water_kg REAL,
  bmr_kcal INTEGER,
  visceral_fat_level INTEGER,
  segmental_lean_la_kg REAL,
  segmental_lean_ra_kg REAL,
  segmental_lean_trunk_kg REAL,
  segmental_lean_ll_kg REAL,
  segmental_lean_rl_kg REAL,
  source TEXT CHECK(source IN('manual','ocr')),
  created_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS goals (
  id INTEGER PRIMARY KEY,
  user_id INTEGER REFERENCES users(id),
  metric TEXT NOT NULL,
  target_value REAL NOT NULL,
  direction TEXT CHECK(direction IN('lte','gte','eq')),
  deadline INTEGER,
  active INTEGER DEFAULT 1,
  created_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_log (
  id INTEGER PRIMARY KEY,
  ts INTEGER NOT NULL,
  actor_chat_id INTEGER,
  action TEXT NOT NULL,
  target TEXT,
  outcome TEXT CHECK(outcome IN('ok','denied','error')),
  detail TEXT
);

CREATE TRIGGER IF NOT EXISTS audit_log_no_update
BEFORE UPDATE ON audit_log
BEGIN
  SELECT RAISE(ABORT, 'audit_log is append only');
END;

CREATE TRIGGER IF NOT EXISTS audit_log_no_delete
BEFORE DELETE ON audit_log
BEGIN
  SELECT RAISE(ABORT, 'audit_log is append only');
END;
