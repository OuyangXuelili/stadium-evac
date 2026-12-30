-- Các bảng trong lakehouse, viết bằng SQL để dễ đọc. Theo mục 7 tài liệu đầu vào của engine, bản 29/12/2026.
-- Iceberg không tự chặn khóa trùng, nên các luật dưới đây được kiểm bằng kiem_tra.py, kiem_su_kien.py và kiem_camera.py trước khi ghi.
CREATE TABLE matches (
  match_id TEXT PRIMARY KEY,
  match_date DATE NOT NULL);

CREATE TABLE areas (
  area_id INTEGER PRIMARY KEY,
  name TEXT NOT NULL UNIQUE,
  seat_class TEXT NOT NULL CHECK (seat_class IN ('standard', 'vip')),
  UNIQUE (area_id, seat_class));

CREATE TABLE seats (
  seat_id INTEGER PRIMARY KEY,
  area_id INTEGER NOT NULL,
  seat_class TEXT NOT NULL,
  block INTEGER NOT NULL, "row" INTEGER NOT NULL, seat_number INTEGER NOT NULL,
  UNIQUE (block, "row", seat_number), UNIQUE (seat_id, seat_class),
  FOREIGN KEY (area_id, seat_class) REFERENCES areas(area_id, seat_class));

CREATE TABLE customers (
  customer_id INTEGER PRIMARY KEY,
  support TEXT NOT NULL DEFAULT '' CHECK (support IN ('', 'assisted', 'wheelchair')));

CREATE TABLE tickets (
  match_id TEXT NOT NULL REFERENCES matches(match_id),
  ticket_id TEXT NOT NULL,
  seat_id INTEGER NOT NULL,
  customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
  age_group TEXT NOT NULL CHECK (age_group IN ('child', 'young', 'adult', 'older')),
  seat_class TEXT NOT NULL,
  companion_ticket_id TEXT,
  status TEXT NOT NULL DEFAULT 'sold' CHECK (status IN ('sold', 'cancelled')),
  updated_at TIMESTAMPTZ,
  PRIMARY KEY (match_id, ticket_id),
  FOREIGN KEY (seat_id, seat_class) REFERENCES seats(seat_id, seat_class),
  FOREIGN KEY (match_id, companion_ticket_id) REFERENCES tickets(match_id, ticket_id));
-- Ghế của vé đã hủy được bán lại, nên chỉ chặn trùng giữa các vé đang bán của cùng một trận
CREATE UNIQUE INDEX one_sold_ticket_per_seat ON tickets (match_id, seat_id) WHERE status = 'sold';
CREATE UNIQUE INDEX one_sold_ticket_per_customer ON tickets (match_id, customer_id) WHERE status = 'sold';

CREATE TABLE events (
  match_id TEXT NOT NULL,
  event_id BIGINT NOT NULL, -- tăng dần theo thời gian trong một trận
  ticket_id TEXT NOT NULL,
  event_type TEXT NOT NULL CHECK (event_type IN ('ticket_scan', 'face_scan', 'seat_enter', 'seat_leave')),
  occurred_at TIMESTAMPTZ NOT NULL,
  location TEXT,
  PRIMARY KEY (match_id, event_id),
  FOREIGN KEY (match_id, ticket_id) REFERENCES tickets(match_id, ticket_id));

-- Số đếm ở từng lối ra, mỗi dòng một khoảng 15 phút. Các khoảng của cùng một lối không được chồng giờ
CREATE TABLE camera (
  match_id TEXT NOT NULL REFERENCES matches(match_id),
  exit_id TEXT NOT NULL,
  start_time TIMESTAMPTZ NOT NULL,
  end_time TIMESTAMPTZ NOT NULL CHECK (end_time > start_time),
  count_in INTEGER NOT NULL, count_out INTEGER NOT NULL,
  updated_at TIMESTAMPTZ,
  PRIMARY KEY (match_id, exit_id, start_time));
