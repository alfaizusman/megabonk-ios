-- Source-only migration. Run with Wrangler D1 migrations apply.
-- Scores are client-reported; this database is not an anti-cheat authority.
CREATE TABLE IF NOT EXISTS runs (
  run_id TEXT PRIMARY KEY NOT NULL,
  player_id TEXT NOT NULL,
  player_name TEXT NOT NULL,
  kills INTEGER NOT NULL CHECK(kills BETWEEN 0 AND 2147483647),
  level INTEGER NOT NULL CHECK(level BETWEEN 0 AND 2147483647),
  duration_seconds INTEGER NOT NULL CHECK(duration_seconds BETWEEN 1 AND 259200),
  character TEXT NOT NULL,
  modded INTEGER NOT NULL CHECK(modded IN (0, 1)),
  game_version TEXT NOT NULL,
  submitted_at INTEGER NOT NULL CHECK(submitted_at > 0),
  week_start INTEGER NOT NULL CHECK(week_start > 0)
) STRICT;

-- Bounded rolling-window rate queries: max accepted runs per install/day is 100.
CREATE INDEX IF NOT EXISTS runs_player_time ON runs (player_id, submitted_at DESC);

-- period_start=0 denotes all-time; otherwise Monday UTC.
-- board_character='*' denotes the all-character board.
CREATE TABLE IF NOT EXISTS best_scores (
  game_version TEXT NOT NULL,
  period_start INTEGER NOT NULL,
  board_character TEXT NOT NULL,
  modded INTEGER NOT NULL CHECK(modded IN (0, 1)),
  player_id TEXT NOT NULL,
  player_name TEXT NOT NULL,
  kills INTEGER NOT NULL,
  level INTEGER NOT NULL,
  duration_seconds INTEGER NOT NULL,
  character TEXT NOT NULL,
  submitted_at INTEGER NOT NULL,
  PRIMARY KEY(game_version, period_start, board_character, modded, player_id)
) STRICT;

-- No whole-table rank scan: the first 50 rows already match the board sort order.
CREATE INDEX IF NOT EXISTS best_scores_rank
  ON best_scores (game_version, period_start, board_character, modded,
                   kills DESC, submitted_at ASC, player_id ASC);

-- Inserting one accepted run and updating its four best-score boards is atomic.
-- Retries never fire this trigger because duplicate run_id inserts do nothing.
CREATE TRIGGER IF NOT EXISTS runs_update_best AFTER INSERT ON runs
BEGIN
  INSERT INTO best_scores (
    game_version, period_start, board_character, modded, player_id, player_name,
    kills, level, duration_seconds, character, submitted_at
  ) VALUES
    (NEW.game_version, 0, '*', NEW.modded, NEW.player_id, NEW.player_name,
      NEW.kills, NEW.level, NEW.duration_seconds, NEW.character, NEW.submitted_at),
    (NEW.game_version, 0, NEW.character, NEW.modded, NEW.player_id, NEW.player_name,
      NEW.kills, NEW.level, NEW.duration_seconds, NEW.character, NEW.submitted_at),
    (NEW.game_version, NEW.week_start, '*', NEW.modded, NEW.player_id, NEW.player_name,
      NEW.kills, NEW.level, NEW.duration_seconds, NEW.character, NEW.submitted_at),
    (NEW.game_version, NEW.week_start, NEW.character, NEW.modded, NEW.player_id, NEW.player_name,
      NEW.kills, NEW.level, NEW.duration_seconds, NEW.character, NEW.submitted_at)
  ON CONFLICT(game_version, period_start, board_character, modded, player_id)
  DO UPDATE SET player_name=excluded.player_name,
                kills=excluded.kills,
                level=excluded.level,
                duration_seconds=excluded.duration_seconds,
                character=excluded.character,
                submitted_at=excluded.submitted_at
  WHERE excluded.kills > best_scores.kills;
END;
