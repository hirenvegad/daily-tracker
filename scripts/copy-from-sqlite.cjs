// One-off: copies the Fly SQLite tracker.db into the Supabase Postgres, in one transaction.
// Creates the tables the app's models define (plus habits.yearly_goal, kept from the old data),
// refuses if they already hold rows, then resets the id sequences and checks the counts.
// Usage: node scripts/copy-from-sqlite.cjs <tracker.db>   (TRACKER_DATABASE_URL read from .env)
const fs = require('node:fs');
const { DatabaseSync } = require('node:sqlite');
const { Client } = require('D:/HIREN/nimtana-dashboard/node_modules/pg');

const env = Object.fromEntries(
  fs
    .readFileSync('.env', 'utf8')
    .split(/\r?\n/)
    .filter((l) => l.includes('=') && !l.startsWith('#'))
    .map((l) => [l.slice(0, l.indexOf('=')), l.slice(l.indexOf('=') + 1)]),
);
const src = new DatabaseSync(process.argv[2], { readOnly: true });

const DDL = `
CREATE TABLE IF NOT EXISTS users (
  id SERIAL PRIMARY KEY,
  email VARCHAR(255) NOT NULL,
  hashed_password VARCHAR(255) NOT NULL,
  created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS ix_users_email ON users (email);
CREATE TABLE IF NOT EXISTS habits (
  id SERIAL PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
  name VARCHAR(255) NOT NULL,
  yearly_goal FLOAT,
  created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_habits_user_id ON habits (user_id);
CREATE TABLE IF NOT EXISTS activities (
  id SERIAL PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
  name VARCHAR(255) NOT NULL,
  unit VARCHAR(50) NOT NULL,
  target FLOAT NOT NULL,
  step FLOAT NOT NULL,
  yearly_goal FLOAT,
  parent_habit_id INTEGER REFERENCES habits (id) ON DELETE SET NULL,
  created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_activities_user_id ON activities (user_id);
CREATE INDEX IF NOT EXISTS ix_activities_parent_habit_id ON activities (parent_habit_id);
CREATE TABLE IF NOT EXISTS habit_logs (
  id SERIAL PRIMARY KEY,
  habit_id INTEGER NOT NULL REFERENCES habits (id) ON DELETE CASCADE,
  log_date DATE NOT NULL,
  done BOOLEAN NOT NULL,
  CONSTRAINT uq_habit_log_date UNIQUE (habit_id, log_date)
);
CREATE INDEX IF NOT EXISTS ix_habit_logs_habit_id ON habit_logs (habit_id);
CREATE INDEX IF NOT EXISTS ix_habit_logs_log_date ON habit_logs (log_date);
CREATE TABLE IF NOT EXISTS activity_logs (
  id SERIAL PRIMARY KEY,
  activity_id INTEGER NOT NULL REFERENCES activities (id) ON DELETE CASCADE,
  log_date DATE NOT NULL,
  value FLOAT NOT NULL,
  CONSTRAINT uq_activity_log_date UNIQUE (activity_id, log_date)
);
CREATE INDEX IF NOT EXISTS ix_activity_logs_activity_id ON activity_logs (activity_id);
CREATE INDEX IF NOT EXISTS ix_activity_logs_log_date ON activity_logs (log_date);
`;

const TABLES = {
  users: ['id', 'email', 'hashed_password', 'created_at'],
  habits: ['id', 'user_id', 'name', 'yearly_goal', 'created_at'],
  activities: ['id', 'user_id', 'name', 'unit', 'target', 'step', 'yearly_goal', 'parent_habit_id', 'created_at'],
  habit_logs: ['id', 'habit_id', 'log_date', 'done'],
  activity_logs: ['id', 'activity_id', 'log_date', 'value'],
};

(async () => {
  const pg = new Client({ connectionString: env.TRACKER_DATABASE_URL, ssl: { rejectUnauthorized: false } });
  await pg.connect();
  console.log('connected:', (await pg.query('select version()')).rows[0].version.split(',')[0]);
  try {
    await pg.query('BEGIN');
    await pg.query(DDL);
    for (const t of Object.keys(TABLES)) {
      const n = (await pg.query(`select count(*)::int n from ${t}`)).rows[0].n;
      if (n) throw new Error(`${t} already has ${n} rows: not copying over it`);
    }
    for (const [t, cols] of Object.entries(TABLES)) {
      const rows = src.prepare(`select ${cols.join(', ')} from ${t} order by id`).all();
      for (const r of rows) {
        const vals = cols.map((c) => (c === 'done' ? Boolean(r[c]) : (r[c] ?? null)));
        await pg.query(`insert into ${t} (${cols.join(', ')}) values (${cols.map((_, i) => `$${i + 1}`).join(', ')})`, vals);
      }
      // Next id after the copied ones (or 1 for an empty table).
      await pg.query(
        `select setval(pg_get_serial_sequence('${t}', 'id'), greatest((select coalesce(max(id), 0) from ${t}), 1), (select count(*) > 0 from ${t}))`,
      );
    }
    await pg.query('COMMIT');
    console.log('committed');
  } catch (e) {
    await pg.query('ROLLBACK');
    console.error('ROLLED BACK:', e.message);
    process.exitCode = 1;
  }
  for (const t of Object.keys(TABLES)) {
    const a = Number(src.prepare(`select count(*) n from ${t}`).get().n);
    const b = (await pg.query(`select count(*)::int n from ${t}`).catch(() => ({ rows: [{ n: 'missing' }] }))).rows[0].n;
    console.log(`${t}: sqlite ${a}  postgres ${b}  ${a === b ? 'OK' : 'DIFFERENT'}`);
  }
  await pg.end();
})();
