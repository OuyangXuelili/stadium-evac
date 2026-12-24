-- Bảng dữ liệu khách cho một trận đấu
CREATE TABLE khu (
  khu_id INTEGER PRIMARY KEY,
  ten TEXT NOT NULL UNIQUE,
  hang_ve TEXT NOT NULL CHECK (hang_ve IN ('vip', 'thuong', 'xe_lan')),
  UNIQUE (khu_id, hang_ve));

CREATE TABLE ghe (
  ghe_id INTEGER PRIMARY KEY,
  khu_id INTEGER NOT NULL,
  hang_ve TEXT NOT NULL,
  khoi INTEGER NOT NULL, hang INTEGER NOT NULL, so_ghe INTEGER NOT NULL,
  UNIQUE (khoi, hang, so_ghe), UNIQUE (ghe_id, hang_ve),
  FOREIGN KEY (khu_id, hang_ve) REFERENCES khu(khu_id, hang_ve));

CREATE TABLE khach (
  khach_id INTEGER PRIMARY KEY,
  ho_tro TEXT NOT NULL DEFAULT '' CHECK (ho_tro IN ('', 'di_kem', 'xe_lan')));

CREATE TABLE ve (
  ma_ve TEXT PRIMARY KEY,
  ghe_id INTEGER NOT NULL UNIQUE,
  khach_id INTEGER NOT NULL UNIQUE REFERENCES khach(khach_id),
  hang_ve TEXT NOT NULL,
  loai_ve TEXT NOT NULL CHECK (loai_ve IN ('tre_em', 'nguoi_tre', 'nguoi_lon', 'nguoi_gia')),
  ma_ve_di_kem TEXT REFERENCES ve(ma_ve),
  FOREIGN KEY (ghe_id, hang_ve) REFERENCES ghe(ghe_id, hang_ve));

CREATE TABLE su_kien (
  su_kien_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  ma_ve TEXT NOT NULL REFERENCES ve(ma_ve),
  loai TEXT NOT NULL CHECK (loai IN ('quet_ve', 'quet_mat', 'vao_ghe', 'roi_ghe')),
  thoi_gian TIMESTAMPTZ NOT NULL,
  diem TEXT);

  

