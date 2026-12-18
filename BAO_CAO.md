# BÁO CÁO PHÂN TÍCH VÀ THIẾT KẾ HỆ THỐNG

## GreenLens — Hệ thống nhận diện và phân loại rác thải bằng thị giác máy tính

> Các biểu đồ trong báo cáo được viết bằng [Mermaid](https://mermaid.js.org/), hiển thị trực tiếp trên GitHub/GitLab và VS Code (với extension Markdown Preview Mermaid).
> Nội dung bám sát mã nguồn hiện tại: backend FastAPI (`src/backend/`), frontend React (`src/frontend/`), pipeline dữ liệu (`src/preprocess/`) và huấn luyện (`src/training/`).

---

## Mục lục

1. [Phân tích yêu cầu hệ thống](#1-phân-tích-yêu-cầu-hệ-thống)
   - 1.1 Giới thiệu và bối cảnh
   - 1.2 Mục tiêu và phạm vi
   - 1.3 Các bên liên quan và tác nhân
   - 1.4 Yêu cầu chức năng
   - 1.5 Yêu cầu phi chức năng
   - 1.6 Kiến trúc tổng thể
   - 1.7 Ràng buộc và giả định
2. [Phân tích các use case](#2-phân-tích-các-use-case)
   - 2.1 Danh sách tác nhân
   - 2.2 Danh sách use case
   - 2.3 Biểu đồ use case tổng quát
   - 2.4 Biểu đồ use case phân rã
3. [Đặc tả use case và biểu đồ hoạt động](#3-đặc-tả-use-case-và-biểu-đồ-hoạt-động)
4. [Biểu đồ trình tự](#4-biểu-đồ-trình-tự)
5. [Thiết kế cơ sở dữ liệu](#5-thiết-kế-cơ-sở-dữ-liệu)

---

## 1. Phân tích yêu cầu hệ thống

### 1.1 Giới thiệu và bối cảnh

Phân loại rác tại nguồn là bước quan trọng để tăng tỷ lệ tái chế và giảm lượng rác chôn lấp. Tuy nhiên, người dân thường không chắc một vật dụng thuộc nhóm nào (hữu cơ, tái chế hay rác còn lại). **GreenLens** là ứng dụng web cho phép người dùng chụp ảnh, tải video hoặc bật camera để hệ thống tự động phát hiện các vật thể rác, cho biết nhóm rác, độ tin cậy và gợi ý cách xử lý.

Bên cạnh phần phục vụ người dùng cuối, hệ thống có:

- **Cổng quản trị (Admin portal)**: quản lý mô hình AI (upload, đánh giá, chọn model phục vụ), theo dõi thống kê sử dụng và người dùng.
- **Pipeline dữ liệu và huấn luyện**: kiểm kê, chuẩn hóa nhãn, làm sạch, chia tập, xuất dataset YOLO; huấn luyện YOLO26n / RT-DETR-L; đánh giá trên tập test.

### 1.2 Mục tiêu và phạm vi

**Mục tiêu**

| # | Mục tiêu |
|---|---|
| M1 | Nhận diện và phân loại vật thể rác theo 3 nhóm: *Phân hủy sinh học* (`Biodegradable`), *Tái chế được* (`recyclable`), *Không tái chế được* (`non_recyclable`). |
| M2 | Hỗ trợ ba nguồn đầu vào: ảnh tĩnh, video tải lên và camera trực tiếp. |
| M3 | Đưa ra gợi ý xử lý cho từng nhóm rác. |
| M4 | Cho phép quản trị viên thay model mà không cần build lại hệ thống, có số liệu đánh giá khách quan trước khi đưa vào sử dụng. |
| M5 | Thống kê mức sử dụng hệ thống (số ảnh, số video, số phút camera, số vật thể theo nhóm, người dùng hoạt động). |

**Phạm vi**

- *Trong phạm vi*: ứng dụng web (frontend + backend + CSDL), quản lý tài khoản, nhận diện, quản trị model, thống kê; pipeline dữ liệu và script huấn luyện chạy bằng dòng lệnh.
- *Ngoài phạm vi*: ứng dụng di động native, lưu trữ lại ảnh/video người dùng, phân quyền chi tiết hơn hai vai trò (user/admin), quên mật khẩu / xác thực email, đa ngôn ngữ.

### 1.3 Các bên liên quan và tác nhân

| Bên liên quan | Vai trò | Quan tâm chính |
|---|---|---|
| Người dân / người dùng cuối | Sử dụng chức năng nhận diện | Kết quả nhanh, dễ hiểu, gợi ý xử lý rõ ràng |
| Quản trị viên hệ thống | Vận hành, chọn model, theo dõi thống kê | Chất lượng model, mức sử dụng, ổn định hệ thống |
| Kỹ sư ML / dữ liệu | Chuẩn bị dữ liệu, huấn luyện, đánh giá model | Dataset sạch, không rò rỉ, metric đáng tin |
| Đơn vị vận hành hạ tầng | Triển khai Docker | Dễ triển khai, cấu hình tập trung, an toàn bí mật |

### 1.4 Yêu cầu chức năng

#### 1.4.1 Nhóm xác thực và tài khoản

| Mã | Yêu cầu |
|---|---|
| FR-01 | Hệ thống cho phép khách đăng ký tài khoản bằng email và mật khẩu (8–128 ký tự). Email được chuẩn hóa về chữ thường và không được trùng. |
| FR-02 | Hệ thống cho phép người dùng đăng nhập bằng email/mật khẩu; phiên đăng nhập là JWT lưu trong cookie `HttpOnly` (`greenlens_access`). |
| FR-03 | Hệ thống cho phép đăng xuất (xóa cookie phiên). |
| FR-04 | Hệ thống tự gán vai trò `admin` cho email thuộc danh sách `ADMIN_EMAILS`, các tài khoản còn lại là `user`. |
| FR-05 | Mọi API nhận diện và quản trị đều yêu cầu đăng nhập; API quản trị yêu cầu vai trò `admin`. |

#### 1.4.2 Nhóm nhận diện (người dùng)

| Mã | Yêu cầu |
|---|---|
| FR-06 | Nhận diện ảnh JPG/PNG tải lên (≤ 20 MiB mặc định), trả về danh sách vật thể: nhãn, nhóm, độ tin cậy, bounding box, gợi ý xử lý. |
| FR-07 | Nhận diện video tải lên: trong lúc phát, trích khung hình liên tục gửi lên server; server theo dõi vật thể (ByteTrack) để **mỗi vật thể chỉ được đếm một lần** trong một lượt phát. |
| FR-08 | Nhận diện qua camera trực tiếp: chụp khung hình định kỳ (~2,2 giây/lần) và hiển thị box lên khung hình. |
| FR-09 | Vẽ bounding box lên ảnh/video/camera theo tọa độ trả về. |
| FR-10 | Hiển thị thống kê của phiên làm việc hiện tại: tổng số vật thể, tỷ lệ tái chế, độ tin cậy gần nhất, phân bố theo nhóm. |
| FR-11 | Trang hướng dẫn phân loại: mô tả 3 nhóm rác, ví dụ thường gặp, cách xử lý và quy trình 3 bước. |
| FR-12 | Ghi nhận mỗi lượt nhận diện (ảnh / lượt phát video / lần bật camera) vào CSDL để phục vụ thống kê. |

#### 1.4.3 Nhóm quản trị

| Mã | Yêu cầu |
|---|---|
| FR-13 | Upload file model `.pt` (≤ 512 MiB mặc định). Sau khi upload, hệ thống tự động đánh giá model **chạy nền** trên tập test. |
| FR-14 | Hiển thị tiến độ đánh giá (phần trăm, thời gian đã chạy, ước lượng thời gian còn lại). |
| FR-15 | Lưu và hiển thị metric đánh giá: Precision, Recall, mAP@50, mAP@50–95. |
| FR-16 | Đánh giá lại một model đã upload. |
| FR-17 | Chọn (kích hoạt) một model để phục vụ nhận diện; chỉ một model được kích hoạt tại một thời điểm. Việc đổi model có hiệu lực ngay, không cần khởi động lại. |
| FR-18 | Trang tổng quan: tổng số người dùng, số ảnh/video/phút camera, số người dùng hoạt động, số vật thể theo nhóm trong N ngày (1–365), biểu đồ 7 ngày gần nhất theo giờ Việt Nam, top 5 người dùng, model đang chạy. |
| FR-19 | Xem lịch sử nhận diện toàn hệ thống, lọc theo loại (ảnh/video/camera), phân trang. |
| FR-20 | Xem danh sách người dùng kèm mức sử dụng (số ảnh, video, phút camera, số vật thể, lần hoạt động cuối). |

#### 1.4.4 Nhóm dữ liệu và huấn luyện (CLI)

| Mã | Yêu cầu |
|---|---|
| FR-21 | Pipeline tiền xử lý 6 bước: `config` → `inventory` → `remap` → `clean` → `split` → `export`, cấu hình bằng `configs/dataset.yaml`. |
| FR-22 | Phát hiện ảnh trùng / gần trùng, chống rò rỉ ảnh giữa các tập train/val/test; chia 80/10/10 theo nhóm với seed cố định. |
| FR-23 | Huấn luyện YOLO26n hoặc RT-DETR-L; đánh giá model trên tập test. |

### 1.5 Yêu cầu phi chức năng

| Mã | Nhóm | Yêu cầu | Cách đáp ứng trong hệ thống |
|---|---|---|---|
| NFR-01 | Bảo mật | Mật khẩu không lưu dạng rõ | Băm bằng `pwdlib` (thuật toán khuyến nghị — Argon2) |
| NFR-02 | Bảo mật | Token không truy cập được từ JavaScript | Cookie `HttpOnly`, `SameSite=Lax`; bắt buộc `Secure` khi `ENVIRONMENT=cloud` |
| NFR-03 | Bảo mật | Bí mật không nằm trong mã nguồn | `JWT_SECRET_KEY` (≥ 32 ký tự) đọc từ `.env`; app dừng ngay khi cấu hình sai |
| NFR-04 | Bảo mật | Chống upload độc hại | Giới hạn kích thước ảnh/model; chỉ nhận `.pt`; bỏ mọi thành phần đường dẫn trong tên file; lưu file dưới tên UUID; chỉ admin được upload model |
| NFR-05 | Hiệu năng | Nhận diện không chặn event loop | Inference và truy cập DB chạy trong threadpool |
| NFR-06 | Hiệu năng | Khung hình video/camera nhẹ | Frontend thu nhỏ khung hình về cạnh dài 1088 px, JPEG chất lượng 0,85 |
| NFR-07 | Hiệu năng | Đánh giá model không làm sập inference | Mỗi thời điểm chỉ một job đánh giá (lock toàn process), chạy trên CPU mặc định |
| NFR-08 | Tin cậy | Job đánh giá bị ngắt khi restart không treo mãi | Lúc khởi động, các job `pending`/`running` được đánh dấu `failed` |
| NFR-09 | Tin cậy | Model lỗi không thay thế model đang chạy | Nạp thử model trước khi ghi DB; lỗi → trả 400, giữ nguyên model cũ |
| NFR-10 | Khả dụng | Triển khai đơn giản | Docker Compose 3 dịch vụ (PostgreSQL, backend, frontend Nginx) có healthcheck |
| NFR-11 | Khả dụng | Không có model vẫn khởi động được | `/predict` trả 503 cho tới khi admin chọn model |
| NFR-12 | Dễ dùng | Giao diện tiếng Việt, responsive, có trạng thái đang xử lý và thông báo lỗi rõ ràng | React + CSS, toast, thanh tiến trình |
| NFR-13 | Chính xác thống kê | Ngày thống kê theo giờ địa phương | Nhóm theo múi giờ `Asia/Ho_Chi_Minh` |
| NFR-14 | Riêng tư | Không lưu ảnh/video người dùng | Server chỉ lưu số đếm theo nhóm, không lưu nội dung ảnh |

### 1.6 Kiến trúc tổng thể

```mermaid
flowchart LR
    subgraph Client["Trình duyệt người dùng"]
        UI["React SPA<br/>User portal / Admin portal"]
        CAM["Camera / File ảnh, video"]
    end

    subgraph FE["Container frontend"]
        NGINX["Nginx<br/>phục vụ SPA + proxy /api"]
    end

    subgraph BE["Container backend"]
        API["FastAPI<br/>auth / predict / admin"]
        YOLO["Ultralytics YOLO<br/>model đang kích hoạt"]
        TRK["BYTETracker<br/>theo phiên video"]
        EVAL["Job đánh giá nền"]
    end

    subgraph DB["Container db"]
        PG[("PostgreSQL 17<br/>users, recognitions, model_runs")]
    end

    VOL[("Volume model_uploads<br/>file .pt")]
    TEST[("Thư mục test/<br/>ảnh + nhãn YOLO")]

    CAM --> UI
    UI -- "HTTPS / HTTP" --> NGINX
    NGINX -- "/api/*" --> API
    API --> YOLO
    API --> TRK
    API --> PG
    API --> EVAL
    EVAL --> VOL
    EVAL --> TEST
    API --> VOL
```

| Tầng | Công nghệ | Trách nhiệm |
|---|---|---|
| Trình bày | React 18 + Vite, Nginx | Giao diện người dùng/quản trị, trích khung hình video/camera, vẽ bounding box |
| Nghiệp vụ | FastAPI, Pydantic, Ultralytics, ByteTrack | Xác thực, nhận diện, theo dõi vật thể, quản lý model, thống kê |
| Dữ liệu | PostgreSQL 17, SQLAlchemy 2 | Tài khoản, lịch sử nhận diện, lịch sử model |
| Lưu trữ file | Docker volume | File trọng số model `.pt`, kết quả đánh giá |
| Offline | Python CLI (`main.py`, `src/training`) | Tiền xử lý dataset, huấn luyện, đánh giá |

### 1.7 Ràng buộc và giả định

- Model là file trọng số Ultralytics (`.pt`). File `.pt` là pickle của PyTorch — nạp file đồng nghĩa với chạy mã trong file, nên **chỉ admin** được upload và hệ thống tin tưởng file ở mức "admin tin nó".
- Model nhận diện xuất ra các lớp có tên chứa `biodegradable`, `recyclable`, `non_recyclable`; lớp khác được xếp vào nhóm "Khác".
- Kết quả AI mang tính tham khảo; người dùng cần đối chiếu quy định thu gom tại địa phương.
- Hệ thống hiện chạy một process backend; tracker video và tiến độ đánh giá nằm trong RAM của process. Khi mở rộng nhiều worker/replica cần sticky session và hàng đợi job riêng.

---

## 2. Phân tích các use case

### 2.1 Danh sách tác nhân

| Tác nhân | Loại | Mô tả |
|---|---|---|
| Khách (Guest) | Chính | Người chưa đăng nhập; chỉ có thể đăng ký hoặc đăng nhập. |
| Người dùng (User) | Chính | Tài khoản đã đăng nhập, vai trò `user`; sử dụng chức năng nhận diện và xem hướng dẫn. |
| Quản trị viên (Admin) | Chính | Tài khoản vai trò `admin`; kế thừa mọi quyền của User và có thêm Admin portal. |
| Kỹ sư ML | Chính (offline) | Chạy pipeline dữ liệu, huấn luyện và đánh giá model bằng dòng lệnh. |
| Mô hình AI (YOLO) | Phụ | Thành phần thực hiện suy luận, trả bounding box và lớp. |
| Bộ hẹn giờ / Job nền | Phụ | Thực hiện đánh giá model sau khi upload/đánh giá lại. |

Quan hệ tổng quát hóa: **Admin → User** (Admin là một User đặc biệt).

### 2.2 Danh sách use case

| Mã | Tên use case | Tác nhân | Yêu cầu liên quan |
|---|---|---|---|
| UC01 | Đăng ký tài khoản | Khách | FR-01, FR-04 |
| UC02 | Đăng nhập | Khách | FR-02 |
| UC03 | Đăng xuất | User, Admin | FR-03 |
| UC04 | Nhận diện rác qua ảnh | User | FR-06, FR-09, FR-12 |
| UC05 | Nhận diện rác qua video | User | FR-07, FR-09, FR-12 |
| UC06 | Nhận diện rác qua camera trực tiếp | User | FR-08, FR-09, FR-12 |
| UC07 | Xem thống kê và lịch sử phiên | User | FR-10 |
| UC08 | Xem hướng dẫn phân loại | User | FR-11 |
| UC09 | Xem tổng quan hệ thống | Admin | FR-18 |
| UC10 | Xem lịch sử nhận diện toàn hệ thống | Admin | FR-19 |
| UC11 | Xem danh sách người dùng | Admin | FR-20 |
| UC12 | Upload model | Admin | FR-13 |
| UC13 | Đánh giá model (chạy nền) | Job nền | FR-13, FR-14, FR-15 |
| UC14 | Đánh giá lại model | Admin | FR-16 |
| UC15 | Kích hoạt model | Admin | FR-17 |
| UC16 | Xem chỉ số và tiến độ đánh giá model | Admin | FR-14, FR-15 |
| UC17 | Tiền xử lý dataset | Kỹ sư ML | FR-21, FR-22 |
| UC18 | Huấn luyện và đánh giá model offline | Kỹ sư ML | FR-23 |

### 2.3 Biểu đồ use case tổng quát

```mermaid
flowchart LR
    Guest(("👤 Khách"))
    User(("👤 Người dùng"))
    Admin(("👤 Quản trị viên"))
    ML(("👤 Kỹ sư ML"))
    AI(("⚙️ Mô hình AI"))
    Job(("⏱ Job nền"))

    subgraph SYS["Hệ thống GreenLens"]
        UC01(["UC01 Đăng ký"])
        UC02(["UC02 Đăng nhập"])
        UC03(["UC03 Đăng xuất"])
        UC04(["UC04 Nhận diện ảnh"])
        UC05(["UC05 Nhận diện video"])
        UC06(["UC06 Nhận diện camera"])
        UC07(["UC07 Xem thống kê phiên"])
        UC08(["UC08 Xem hướng dẫn"])
        UC09(["UC09 Xem tổng quan hệ thống"])
        UC10(["UC10 Xem lịch sử nhận diện"])
        UC11(["UC11 Xem người dùng"])
        UC12(["UC12 Upload model"])
        UC13(["UC13 Đánh giá model"])
        UC14(["UC14 Đánh giá lại model"])
        UC15(["UC15 Kích hoạt model"])
        UC16(["UC16 Xem chỉ số model"])
        UC17(["UC17 Tiền xử lý dataset"])
        UC18(["UC18 Huấn luyện model"])
    end

    Guest --- UC01
    Guest --- UC02
    User --- UC03
    User --- UC04
    User --- UC05
    User --- UC06
    User --- UC07
    User --- UC08
    Admin -. "kế thừa" .-> User
    Admin --- UC09
    Admin --- UC10
    Admin --- UC11
    Admin --- UC12
    Admin --- UC14
    Admin --- UC15
    Admin --- UC16
    ML --- UC17
    ML --- UC18
    UC04 --- AI
    UC05 --- AI
    UC06 --- AI
    UC13 --- Job
    UC12 -. "«include»" .-> UC13
    UC14 -. "«include»" .-> UC13
```

### 2.4 Biểu đồ use case phân rã

#### 2.4.1 Phân rã nhóm "Xác thực"

```mermaid
flowchart LR
    Guest(("👤 Khách"))
    User(("👤 Người dùng"))
    UC01(["UC01 Đăng ký"])
    UC02(["UC02 Đăng nhập"])
    UC03(["UC03 Đăng xuất"])
    V(["Kiểm tra định dạng email/mật khẩu"])
    R(["Xác định vai trò theo ADMIN_EMAILS"])
    C(["Cấp cookie JWT"])
    Guest --- UC01
    Guest --- UC02
    User --- UC03
    UC01 -. "«include»" .-> V
    UC02 -. "«include»" .-> V
    UC01 -. "«include»" .-> R
    UC01 -. "«include»" .-> C
    UC02 -. "«include»" .-> C
```

#### 2.4.2 Phân rã nhóm "Nhận diện"

```mermaid
flowchart LR
    User(("👤 Người dùng"))
    UC04(["UC04 Nhận diện ảnh"])
    UC05(["UC05 Nhận diện video"])
    UC06(["UC06 Nhận diện camera"])
    AUTH(["Xác thực phiên đăng nhập"])
    DET(["Suy luận YOLO trên một khung hình"])
    TRK(["Theo dõi vật thể - ByteTrack"])
    REC(["Ghi nhận lượt nhận diện"])
    BOX(["Vẽ bounding box và gợi ý xử lý"])
    User --- UC04
    User --- UC05
    User --- UC06
    UC04 -. "«include»" .-> AUTH
    UC05 -. "«include»" .-> AUTH
    UC06 -. "«include»" .-> AUTH
    UC04 -. "«include»" .-> DET
    UC05 -. "«include»" .-> DET
    UC06 -. "«include»" .-> DET
    UC05 -. "«include»" .-> TRK
    DET -. "«include»" .-> REC
    DET -. "«include»" .-> BOX
```

#### 2.4.3 Phân rã nhóm "Quản trị model"

```mermaid
flowchart LR
    Admin(("👤 Quản trị viên"))
    Job(("⏱ Job nền"))
    UC12(["UC12 Upload model"])
    UC13(["UC13 Đánh giá model"])
    UC14(["UC14 Đánh giá lại model"])
    UC15(["UC15 Kích hoạt model"])
    UC16(["UC16 Xem chỉ số và tiến độ"])
    CHK(["Kiểm tra quyền admin"])
    Admin --- UC12
    Admin --- UC14
    Admin --- UC15
    Admin --- UC16
    Job --- UC13
    UC12 -. "«include»" .-> UC13
    UC14 -. "«include»" .-> UC13
    UC12 -. "«include»" .-> CHK
    UC14 -. "«include»" .-> CHK
    UC15 -. "«include»" .-> CHK
    UC16 -. "«include»" .-> CHK
```

---

## 3. Đặc tả use case và biểu đồ hoạt động

> Quy ước: mỗi use case gồm bảng đặc tả (tác nhân, tiền/hậu điều kiện, luồng sự kiện chính, luồng thay thế/ngoại lệ) và biểu đồ hoạt động. Biểu đồ hoạt động chia làn (swimlane) theo Người dùng – Frontend – Backend khi cần.

### 3.1 UC01 — Đăng ký tài khoản

| Mục | Nội dung |
|---|---|
| Mã | UC01 |
| Tác nhân | Khách |
| Mô tả | Khách tạo tài khoản mới bằng email và mật khẩu, được đăng nhập ngay sau khi đăng ký. |
| Tiền điều kiện | Khách chưa đăng nhập. |
| Hậu điều kiện | Bản ghi mới trong bảng `users`; trình duyệt nhận cookie `greenlens_access`; giao diện chuyển vào User portal. |
| Kích hoạt | Khách chọn "Đăng ký" trên trang xác thực. |

**Luồng sự kiện chính**

1. Khách chọn tab "Đăng ký", nhập email và mật khẩu.
2. Frontend gửi `POST /api/auth/register` với `{email, password}`.
3. Backend kiểm tra email hợp lệ, mật khẩu dài 8–128 ký tự; chuẩn hóa email (bỏ khoảng trắng, chữ thường).
4. Backend băm mật khẩu, xác định vai trò (`admin` nếu email thuộc `ADMIN_EMAILS`, ngược lại `user`).
5. Backend lưu tài khoản vào CSDL.
6. Backend tạo JWT (sub, email, iss, iat, exp, jti), đặt cookie `HttpOnly`, trả `201` kèm `{id, email, role}`.
7. Frontend lưu thông tin người dùng vào state và hiển thị trang tổng quan.

**Luồng thay thế / ngoại lệ**

| Bước | Điều kiện | Xử lý |
|---|---|---|
| 3a | Email sai định dạng hoặc mật khẩu ngắn/dài | Trả `422`; frontend hiển thị lỗi, quay lại bước 1. |
| 5a | Email đã tồn tại (vi phạm unique) | Rollback, trả `409 "Email này đã được đăng ký."`. |
| 2a | Mất kết nối server | Frontend hiển thị thông báo lỗi kết nối. |

```mermaid
flowchart TD
    S((Bắt đầu)) --> A["Khách nhập email, mật khẩu"]
    A --> B["Frontend gửi POST /auth/register"]
    B --> C{"Dữ liệu hợp lệ?"}
    C -- "Không" --> E1["Trả 422 - hiển thị lỗi"] --> A
    C -- "Có" --> D["Chuẩn hóa email, băm mật khẩu"]
    D --> F["Xác định vai trò theo ADMIN_EMAILS"]
    F --> G["INSERT users"]
    G --> H{"Email đã tồn tại?"}
    H -- "Có" --> E2["Rollback, trả 409"] --> A
    H -- "Không" --> I["Tạo JWT, đặt cookie HttpOnly"]
    I --> J["Trả 201 + thông tin user"]
    J --> K["Frontend vào User portal"]
    K --> X((Kết thúc))
```

### 3.2 UC02 — Đăng nhập

| Mục | Nội dung |
|---|---|
| Mã | UC02 |
| Tác nhân | Khách |
| Mô tả | Khách xác thực bằng email/mật khẩu để sử dụng hệ thống. |
| Tiền điều kiện | Tài khoản đã tồn tại. |
| Hậu điều kiện | Trình duyệt có cookie JWT hợp lệ (mặc định 720 phút). Nếu là admin, giao diện hiển thị nút vào Admin portal. |

**Luồng sự kiện chính**

1. Khách nhập email, mật khẩu và nhấn "Đăng nhập".
2. Frontend gửi `POST /api/auth/login`.
3. Backend kiểm tra định dạng, tìm user theo email.
4. Backend xác minh mật khẩu với giá trị băm.
5. Backend tạo JWT, đặt cookie, trả thông tin user.
6. Frontend hiển thị trang tổng quan theo vai trò.

**Luồng thay thế / ngoại lệ**

| Bước | Điều kiện | Xử lý |
|---|---|---|
| 3a | Sai định dạng | `422`. |
| 3b / 4a | Không tìm thấy email hoặc sai mật khẩu | `401 "Email hoặc mật khẩu không chính xác."` (không tiết lộ email có tồn tại hay không). |
| 0a | Mở lại trang khi đã có cookie hợp lệ | Frontend gọi `GET /auth/me`, nếu `200` thì vào thẳng hệ thống, bỏ qua UC02. |

```mermaid
flowchart TD
    S((Bắt đầu)) --> M["Frontend gọi GET /auth/me"]
    M --> N{"Cookie còn hợp lệ?"}
    N -- "Có" --> K["Vào User portal"]
    N -- "Không" --> A["Hiển thị form đăng nhập"]
    A --> B["Khách nhập email, mật khẩu"]
    B --> C["POST /auth/login"]
    C --> D{"Tìm thấy user và mật khẩu đúng?"}
    D -- "Không" --> E["Trả 401 - hiển thị lỗi"] --> B
    D -- "Có" --> F["Tạo JWT, đặt cookie"]
    F --> G{"role = admin?"}
    G -- "Có" --> H["Hiện nút Admin portal"] --> K
    G -- "Không" --> K
    K --> X((Kết thúc))
```

### 3.3 UC03 — Đăng xuất

| Mục | Nội dung |
|---|---|
| Tác nhân | User, Admin |
| Tiền điều kiện | Đang đăng nhập. |
| Hậu điều kiện | Cookie phiên bị xóa; giao diện quay về trang đăng nhập. |
| Luồng chính | 1. Người dùng nhấn "Đăng xuất". 2. Frontend gửi `POST /api/auth/logout`. 3. Backend xóa cookie, trả thông báo. 4. Frontend xóa state người dùng, hiển thị trang đăng nhập. |
| Ngoại lệ | Lỗi mạng ở bước 2: frontend vẫn xóa state người dùng (khối `finally`). |
| Ghi chú | JWT là stateless — token đã phát hành vẫn hợp lệ tới khi hết hạn nếu bị sao chép trước đó; cookie `HttpOnly` giảm rủi ro này. |

```mermaid
flowchart TD
    S((Bắt đầu)) --> A["Nhấn Đăng xuất"] --> B["POST /auth/logout"]
    B --> C{"Thành công?"}
    C -- "Có" --> D["Backend xóa cookie"] --> E["Xóa state user"]
    C -- "Không" --> E
    E --> F["Hiển thị trang đăng nhập"] --> X((Kết thúc))
```

### 3.4 UC04 — Nhận diện rác qua ảnh

| Mục | Nội dung |
|---|---|
| Mã | UC04 |
| Tác nhân | Người dùng (chính), Mô hình AI (phụ) |
| Mô tả | Người dùng tải một ảnh, hệ thống phát hiện các vật thể rác, hiển thị bounding box, nhóm rác, độ tin cậy và gợi ý xử lý. |
| Tiền điều kiện | Đã đăng nhập; admin đã kích hoạt một model. |
| Hậu điều kiện | Kết quả hiển thị trên giao diện; bảng `recognitions` có thêm một bản ghi `kind = image`; thống kê phiên ở client được cộng dồn. |

**Luồng sự kiện chính**

1. Người dùng vào trang "Nhận diện", chọn chế độ "Ảnh".
2. Người dùng chọn file ảnh; frontend hiển thị ảnh xem trước.
3. Người dùng nhấn "Phân tích".
4. Frontend gửi bytes ảnh tới `POST /api/predict/image` (`Content-Type: application/octet-stream`).
5. Backend xác thực cookie JWT.
6. Backend kiểm tra kích thước (header `Content-Length` và khi đọc stream) không vượt `MAX_IMAGE_BYTES`.
7. Backend giải mã ảnh bằng Pillow, chuyển RGB.
8. Backend chạy model (`imgsz=1088`, `conf=0.2`, `max_det=1000`), ánh xạ lớp → nhóm (`organic`, `recycle`, `non_recyclable`, `other`) và gợi ý xử lý; sắp xếp theo độ tin cậy giảm dần.
9. Backend ghi một lượt nhận diện (`kind=image`, số vật thể theo nhóm).
10. Backend trả `{found, detections[], image_size}`.
11. Frontend vẽ bounding box, hiển thị vật thể có độ tin cậy cao nhất ở thẻ kết quả, cập nhật thống kê phiên và hiện thông báo "Model phát hiện N vật thể".

**Luồng thay thế / ngoại lệ**

| Bước | Điều kiện | Xử lý |
|---|---|---|
| 5a | Chưa đăng nhập / token hết hạn | `401`; frontend hiển thị lỗi. |
| 6a | Ảnh vượt giới hạn | `413 "Ảnh phải có dung lượng nhỏ hơn 20 MB."`. |
| 6b | Ảnh rỗng hoặc `Content-Length` không phải số | `400`. |
| 7a | Không đọc được ảnh (sai định dạng, ảnh bom giải nén) | `400 "Không đọc được ảnh. Hãy thử ảnh JPG hoặc PNG."`. |
| 8a | Chưa có model được kích hoạt | `503 "Chưa có model nhận diện..."`. |
| 10a | Không phát hiện vật thể | Trả `found=false` + thông điệp; frontend hiện "Model chưa phát hiện vật thể". Lượt vẫn được ghi nhận. |

```mermaid
flowchart TD
    subgraph U["Người dùng"]
        A["Chọn chế độ Ảnh"] --> B["Chọn file ảnh"]
        C["Nhấn Phân tích"]
    end
    subgraph F["Frontend"]
        B --> P["Hiển thị ảnh xem trước"] --> C
        C --> D["POST /predict/image"]
        R1["Vẽ bbox, thẻ kết quả, cập nhật thống kê phiên"]
        R2["Hiển thị lỗi"]
    end
    subgraph S["Backend"]
        D --> E{"JWT hợp lệ?"}
        E -- "Không" --> R2
        E -- "Có" --> G{"Kích thước hợp lệ?"}
        G -- "Không" --> R2
        G -- "Có" --> H{"Giải mã được ảnh?"}
        H -- "Không" --> R2
        H -- "Có" --> I{"Đã có model?"}
        I -- "Không" --> R2
        I -- "Có" --> J["Suy luận YOLO, ánh xạ nhóm rác"]
        J --> K["Ghi recognitions kind=image"]
        K --> L["Trả found, detections, image_size"]
        L --> R1
    end
```

### 3.5 UC05 — Nhận diện rác qua video

| Mục | Nội dung |
|---|---|
| Mã | UC05 |
| Tác nhân | Người dùng, Mô hình AI |
| Mô tả | Người dùng tải video; trong lúc phát, hệ thống nhận diện liên tục từng khung hình, vẽ box theo thời gian thực và đếm **mỗi vật thể một lần** nhờ theo dõi (tracking). |
| Tiền điều kiện | Đã đăng nhập; có model được kích hoạt; trình duyệt phát được định dạng video. |
| Hậu điều kiện | Một bản ghi `recognitions` (`kind=video`) cho mỗi lượt phát, chứa số khung hình, số vật thể theo nhóm và danh sách `track_id` đã đếm. |

**Luồng sự kiện chính**

1. Người dùng chọn chế độ "Video" và chọn file video.
2. Frontend tạo **mã phiên (UUID)** mới, xóa tập `track_id` đã thấy.
3. Người dùng nhấn phát (hoặc "Phân tích").
4. Trong khi video đang phát, frontend lặp:
   1. Chụp khung hình hiện tại, thu nhỏ về cạnh dài ≤ 1088 px, nén JPEG.
   2. Gửi `POST /api/predict/video/frame?session=<uuid>`.
   3. Backend lấy (hoặc tạo) **BYTETracker riêng của phiên**, chạy model, cập nhật tracker để gán `track_id` cho từng box.
   4. Backend ghi khung hình vào bản ghi phiên: chỉ cộng các box có `track_id` chưa có trong `seen_tracks`.
   5. Frontend vẽ tất cả box, nhưng chỉ cộng vào thống kê phiên các box có `track_id` mới.
   6. Chờ 150 ms sau khi nhận phản hồi rồi lặp lại.
5. Khi người dùng tạm dừng hoặc video kết thúc, vòng lặp dừng.

**Luồng thay thế / ngoại lệ**

| Bước | Điều kiện | Xử lý |
|---|---|---|
| 3a | Trình duyệt không phát được video | Hiển thị "Không phát được video này." |
| 4a | Người dùng tua (seek) | Xóa kết quả đang vẽ, tiếp tục cùng phiên. |
| 4b | Phát lại từ đầu (`currentTime = 0`) | Tạo phiên mới, xóa `track_id` đã thấy. |
| 4.3a | Box chưa được tracker xác nhận | Vẫn trả về để vẽ, `track_id = null`, không được đếm. |
| 4.4a | `session` đã thuộc user khác hoặc loại khác | Không ghi đè bản ghi. |
| 4.2a | Lỗi mạng/401/503 | Hiển thị lỗi, vòng lặp tiếp tục ở khung hình sau. |
| — | Đổi sang chế độ khác | Dừng nhận diện video. |

```mermaid
flowchart TD
    S((Bắt đầu)) --> A["Chọn file video"]
    A --> B["Tạo session UUID, xóa seen_tracks"]
    B --> C["Nhấn phát"]
    C --> D{"Video đang phát?"}
    D -- "Không" --> Z["Dừng vòng lặp"] --> X((Kết thúc))
    D -- "Có" --> E["Chụp và thu nhỏ khung hình"]
    E --> F["POST /predict/video/frame?session"]
    F --> G["Backend: tracker của phiên + YOLO"]
    G --> H["Gán track_id cho box"]
    H --> I["Cộng box có track_id mới vào recognitions"]
    I --> J["Frontend vẽ mọi box"]
    J --> K["Đếm box có track_id mới vào thống kê phiên"]
    K --> L["Chờ 150 ms"] --> D
```

### 3.6 UC06 — Nhận diện rác qua camera trực tiếp

| Mục | Nội dung |
|---|---|
| Mã | UC06 |
| Tác nhân | Người dùng, Mô hình AI |
| Mô tả | Người dùng bật camera; hệ thống chụp khung hình định kỳ và hiển thị kết quả lên luồng camera. |
| Tiền điều kiện | Đã đăng nhập; có model; trình duyệt hỗ trợ `getUserMedia` (HTTPS hoặc localhost) và người dùng cấp quyền camera. |
| Hậu điều kiện | Một bản ghi `recognitions` (`kind=camera`) cho mỗi lần bật camera; thời lượng = `last_frame_at − started_at`. |

**Luồng sự kiện chính**

1. Người dùng chọn chế độ "Camera" và nhấn "Bật camera".
2. Frontend xin quyền camera (ưu tiên camera sau), tạo mã phiên mới.
3. Sau 0,9 giây, frontend chụp khung hình và gửi `POST /api/predict/camera/frame?session=<uuid>`.
4. Backend chạy model (không tracking), ghi khung hình vào phiên (kể cả khi không có vật thể, để tính thời lượng).
5. Frontend vẽ box lên khung camera, cộng mọi vật thể vào thống kê phiên.
6. Chờ 2,2 giây sau phản hồi rồi lặp lại bước 3.
7. Người dùng nhấn "Tắt camera": frontend dừng hẹn giờ và giải phóng thiết bị.

**Luồng thay thế / ngoại lệ**

| Bước | Điều kiện | Xử lý |
|---|---|---|
| 2a | Trình duyệt không hỗ trợ camera | "Trình duyệt này không hỗ trợ camera. Hãy mở ứng dụng qua HTTPS hoặc localhost." |
| 2b | Người dùng từ chối quyền | "Không mở được camera. Hãy cấp quyền truy cập camera trên trình duyệt." |
| 3a | Camera chưa sẵn sàng khung hình | Bỏ qua lượt này. |
| — | Người dùng chuyển sang chế độ khác / chọn file | Tự động tắt camera. |

```mermaid
flowchart TD
    S((Bắt đầu)) --> A["Nhấn Bật camera"]
    A --> B{"Hỗ trợ getUserMedia?"}
    B -- "Không" --> E1["Báo lỗi trình duyệt"] --> X((Kết thúc))
    B -- "Có" --> C{"Được cấp quyền?"}
    C -- "Không" --> E2["Báo lỗi quyền camera"] --> X
    C -- "Có" --> D["Tạo session UUID, hiển thị luồng camera"]
    D --> F["Chờ 0,9 giây"]
    F --> G{"Camera còn bật?"}
    G -- "Không" --> H["Giải phóng camera"] --> X
    G -- "Có" --> I["Chụp khung hình, POST /predict/camera/frame"]
    I --> J["Backend suy luận, ghi frame vào phiên"]
    J --> K["Vẽ box, cộng thống kê phiên"]
    K --> L["Chờ 2,2 giây"] --> G
```

### 3.7 UC07 — Xem thống kê và lịch sử phiên

| Mục | Nội dung |
|---|---|
| Tác nhân | Người dùng |
| Mô tả | Xem tổng số vật thể đã nhận diện, tỷ lệ tái chế, độ tin cậy gần nhất và phân bố theo nhóm trong phiên làm việc hiện tại. |
| Tiền điều kiện | Đã đăng nhập. |
| Hậu điều kiện | Không thay đổi dữ liệu. |
| Luồng chính | 1. Người dùng mở "Tổng quan" hoặc "Lịch sử". 2. Frontend tính từ bộ đếm trong bộ nhớ: tổng = Σ các nhóm; tỷ lệ tái chế = `recycle / tổng`. 3. Hiển thị thẻ thống kê và danh sách nhóm có số lượng > 0. |
| Luồng thay thế | 2a. Chưa nhận diện lần nào: hiển thị trạng thái rỗng "Chưa có phiên nhận diện". |
| Ghi chú | Thống kê này thuộc phiên trình duyệt (mất khi tải lại trang); thống kê bền vững nằm ở phía admin (UC09–UC11). |

```mermaid
flowchart TD
    S((Bắt đầu)) --> A["Mở trang Tổng quan / Lịch sử"]
    A --> B["Đọc bộ đếm phiên trong state"]
    B --> C{"Tổng > 0?"}
    C -- "Không" --> D["Hiển thị trạng thái rỗng"]
    C -- "Có" --> E["Tính tỷ lệ tái chế"] --> F["Hiển thị thẻ thống kê và danh sách nhóm"]
    D --> X((Kết thúc))
    F --> X
```

### 3.8 UC08 — Xem hướng dẫn phân loại

| Mục | Nội dung |
|---|---|
| Tác nhân | Người dùng |
| Mô tả | Xem cẩm nang 3 nhóm rác (nhãn model, ví dụ, cách xử lý) và quy trình "Nhận diện → Kiểm tra → Phân loại". |
| Luồng chính | 1. Người dùng chọn "Hướng dẫn" trên thanh bên. 2. Hệ thống hiển thị nội dung tĩnh. 3. Người dùng có thể nhấn "Bắt đầu nhận diện" để chuyển sang UC04–UC06. |

```mermaid
flowchart TD
    S((Bắt đầu)) --> A["Chọn Hướng dẫn"] --> B["Hiển thị 3 nhóm rác và quy trình 3 bước"]
    B --> C{"Nhấn Bắt đầu nhận diện?"}
    C -- "Có" --> D["Chuyển tới trang Nhận diện"] --> X((Kết thúc))
    C -- "Không" --> X
```

### 3.9 UC09 — Xem tổng quan hệ thống

| Mục | Nội dung |
|---|---|
| Tác nhân | Quản trị viên |
| Tiền điều kiện | Đăng nhập với vai trò `admin`, đã mở Admin portal. |
| Hậu điều kiện | Không thay đổi dữ liệu. |

**Luồng sự kiện chính**

1. Admin mở Admin portal → "Tổng quan".
2. Frontend gọi `GET /api/admin/overview?days=30`.
3. Backend kiểm tra quyền admin.
4. Backend tính:
   - tổng số tài khoản;
   - tóm tắt `days` ngày gần nhất: số ảnh, số video, số phút camera, số người dùng hoạt động, số vật thể theo nhóm;
   - số lượt theo loại cho 7 ngày gần nhất (theo giờ `Asia/Ho_Chi_Minh`, ngày không có dữ liệu = 0);
   - top 5 người dùng theo số vật thể;
   - tên model đang chạy.
5. Frontend hiển thị thẻ số liệu, biểu đồ 7 ngày, bảng top người dùng.

**Ngoại lệ**: 3a. Không phải admin → `403 "Chỉ admin được phép truy cập."`; 3b. Chưa đăng nhập → `401`; 2a. `days` ngoài khoảng 1–365 → `422`.

```mermaid
flowchart TD
    S((Bắt đầu)) --> A["Mở Admin portal - Tổng quan"]
    A --> B["GET /admin/overview?days=30"]
    B --> C{"role = admin?"}
    C -- "Không" --> E["403"] --> X((Kết thúc))
    C -- "Có" --> D["Đếm tổng user"]
    D --> F["Tóm tắt N ngày: ảnh, video, phút camera, nhóm rác"]
    F --> G["Gom 7 ngày theo giờ VN"]
    G --> H["Top 5 user theo số vật thể"]
    H --> I["Trả JSON"] --> J["Vẽ thẻ số liệu, biểu đồ, bảng"] --> X
```

### 3.10 UC10 — Xem lịch sử nhận diện toàn hệ thống

| Mục | Nội dung |
|---|---|
| Tác nhân | Quản trị viên |
| Luồng chính | 1. Admin chọn "Lịch sử nhận diện". 2. Frontend gọi `GET /api/admin/recognitions?limit=50&offset=0[&kind=...]`. 3. Backend kiểm tra quyền, truy vấn `recognitions` JOIN `users`, sắp xếp mới nhất trước. 4. Trả về tóm tắt toàn thời gian và danh sách: email, loại, số khung hình, số vật thể theo nhóm, thời lượng (giây), thời điểm bắt đầu. 5. Admin có thể lọc theo loại (Ảnh/Video/Camera) hoặc chuyển trang. |
| Ngoại lệ | `kind` không thuộc `image`, `video`, `camera` hoặc `limit` ngoài 1–200 → `422`; không phải admin → `403`. |

```mermaid
flowchart TD
    S((Bắt đầu)) --> A["Chọn Lịch sử nhận diện"]
    A --> B["Chọn bộ lọc loại, trang"]
    B --> C["GET /admin/recognitions"]
    C --> D{"Tham số hợp lệ?"}
    D -- "Không" --> E["422"] --> X((Kết thúc))
    D -- "Có" --> F["JOIN recognitions-users, ORDER BY started_at DESC"]
    F --> G["Hiển thị bảng lịch sử"]
    G --> H{"Đổi bộ lọc / trang?"}
    H -- "Có" --> B
    H -- "Không" --> X
```

### 3.11 UC11 — Xem danh sách người dùng

| Mục | Nội dung |
|---|---|
| Tác nhân | Quản trị viên |
| Luồng chính | 1. Admin chọn "Người dùng". 2. Frontend gọi `GET /api/admin/users`. 3. Backend LEFT JOIN `users` với `recognitions`, gom nhóm theo user: số ảnh, số video, phút camera, tổng vật thể, lần hoạt động cuối; sắp xếp theo số vật thể giảm dần. 4. Hiển thị bảng. |
| Ghi chú | Người dùng chưa từng nhận diện vẫn xuất hiện (LEFT JOIN) với số liệu 0. |

```mermaid
flowchart TD
    S((Bắt đầu)) --> A["Chọn Người dùng"] --> B["GET /admin/users"]
    B --> C["LEFT JOIN users-recognitions, GROUP BY user"]
    C --> D["Sắp xếp theo số vật thể giảm dần"] --> E["Hiển thị bảng"] --> X((Kết thúc))
```

### 3.12 UC12 — Upload model

| Mục | Nội dung |
|---|---|
| Mã | UC12 |
| Tác nhân | Quản trị viên |
| Mô tả | Admin tải lên file trọng số `.pt`; hệ thống lưu file và tự động xếp job đánh giá chạy nền (UC13). |
| Tiền điều kiện | Đăng nhập vai trò admin. |
| Hậu điều kiện | File lưu trong `MODEL_UPLOAD_DIR` với tên `<uuid>.pt`; bản ghi `model_runs` trạng thái `pending`; job đánh giá được xếp. |

**Luồng sự kiện chính**

1. Admin vào "Model & đánh giá", chọn file `.pt`.
2. Frontend gửi `POST /api/admin/models?filename=<tên gốc>` với nội dung file.
3. Backend kiểm tra quyền admin và tên file (chỉ lấy phần tên, phải đuôi `.pt`).
4. Backend sinh `storage_key = <uuid>.pt`, ghi stream vào đĩa, kiểm tra kích thước ≤ `MAX_MODEL_BYTES`.
5. Backend tạo bản ghi `model_runs` (`pending`, `uploaded_by` = email admin).
6. Backend xếp tác vụ nền `run_evaluation(run_id)` và trả `202 Accepted`.
7. Frontend thêm model vào danh sách, bắt đầu poll trạng thái mỗi 2 giây (UC16).

**Ngoại lệ**

| Bước | Điều kiện | Xử lý |
|---|---|---|
| 3a | Không phải file `.pt` | `400 "Model phải là file .pt của YOLO."` |
| 4a | Vượt giới hạn | Xóa file dở, `413`. |
| 4b | File rỗng | Xóa file, `400 "Chưa nhận được dữ liệu model."` |
| 4c | Client ngắt kết nối giữa chừng | Xóa file dở trên đĩa. |

```mermaid
flowchart TD
    S((Bắt đầu)) --> A["Admin chọn file .pt"]
    A --> B["POST /admin/models?filename"]
    B --> C{"Là admin?"}
    C -- "Không" --> E0["403"] --> X((Kết thúc))
    C -- "Có" --> D{"Đuôi .pt?"}
    D -- "Không" --> E1["400"] --> X
    D -- "Có" --> F["Sinh storage_key uuid.pt"]
    F --> G["Ghi stream ra đĩa"]
    G --> H{"Vượt giới hạn / rỗng / ngắt kết nối?"}
    H -- "Có" --> I["Xóa file dở, trả lỗi"] --> X
    H -- "Không" --> J["INSERT model_runs status=pending"]
    J --> K["Xếp job run_evaluation"]
    K --> L["Trả 202"] --> M["Frontend poll trạng thái"] --> X
```

### 3.13 UC13 — Đánh giá model (job nền)

| Mục | Nội dung |
|---|---|
| Tác nhân | Job nền (kích hoạt bởi UC12/UC14) |
| Mô tả | Chạy validation của Ultralytics trên split `test` của `EVAL_DATA_YAML`, ghi metric vào CSDL. |
| Tiền điều kiện | Bản ghi `model_runs` ở trạng thái `pending`. |
| Hậu điều kiện | Trạng thái `done` kèm `metrics` (precision, recall, map50, map50_95, imgsz, save_dir) hoặc `failed` kèm `error`; `finished_at` được ghi. |

**Luồng sự kiện chính**

1. Job chờ lấy **khóa đánh giá toàn process** (mỗi lúc chỉ một job).
2. Đọc bản ghi, đặt `status = running`, khởi tạo tiến độ trong RAM.
3. Kiểm tra file trọng số và file YAML dữ liệu tồn tại.
4. Chạy validation; sau mỗi batch cập nhật (đã xong, tổng, thời điểm bắt đầu).
5. Ghi `status = done`, `metrics`, `finished_at`; xóa tiến độ trong RAM; nhả khóa.

**Ngoại lệ**

| Bước | Điều kiện | Xử lý |
|---|---|---|
| 2a | Bản ghi không còn | Kết thúc job. |
| 3a | Thiếu file | `status = failed`, `error` = thông báo thiếu file. |
| 4a | Lỗi bất kỳ khi đánh giá | `status = failed`, `error = "<Loại lỗi>: <chi tiết>"`. |
| — | Backend khởi động lại khi job đang chạy | Lúc khởi động, mọi run `pending`/`running` chuyển `failed` với lỗi "Job bị ngắt do backend khởi động lại." |

```mermaid
flowchart TD
    S((Bắt đầu)) --> A["Chờ khóa đánh giá"]
    A --> B{"Bản ghi còn tồn tại?"}
    B -- "Không" --> X((Kết thúc))
    B -- "Có" --> C["status = running, khởi tạo tiến độ"]
    C --> D{"Đủ file weights và YAML?"}
    D -- "Không" --> F1["status = failed, ghi error"]
    D -- "Có" --> E["Chạy validation split test"]
    E --> G["Cập nhật tiến độ mỗi batch"]
    G --> H{"Có lỗi?"}
    H -- "Có" --> F1
    H -- "Không" --> I["status = done, ghi metrics"]
    F1 --> J["Ghi finished_at, xóa tiến độ, nhả khóa"]
    I --> J --> X
```

### 3.14 UC14 — Đánh giá lại model

| Mục | Nội dung |
|---|---|
| Tác nhân | Quản trị viên |
| Tiền điều kiện | Model đã upload, không ở trạng thái `pending`/`running`, file còn trên server. |
| Luồng chính | 1. Admin nhấn "Đánh giá lại" trên một model. 2. `POST /api/admin/models/{id}/reeval`. 3. Backend kiểm tra tồn tại, trạng thái và file. 4. Đặt lại `status=pending`, xóa `metrics`, `error`, `finished_at`. 5. Xếp job UC13, trả `202`. |
| Ngoại lệ | Không tìm thấy → `404`; đang đánh giá → `409`; file đã mất → `410`. |

```mermaid
flowchart TD
    S((Bắt đầu)) --> A["Nhấn Đánh giá lại"] --> B["POST /admin/models/id/reeval"]
    B --> C{"Tìm thấy run?"}
    C -- "Không" --> E1["404"] --> X((Kết thúc))
    C -- "Có" --> D{"Đang pending/running?"}
    D -- "Có" --> E2["409"] --> X
    D -- "Không" --> F{"File còn?"}
    F -- "Không" --> E3["410"] --> X
    F -- "Có" --> G["Reset trạng thái về pending"] --> H["Xếp job UC13, trả 202"] --> X
```

### 3.15 UC15 — Kích hoạt model

| Mục | Nội dung |
|---|---|
| Mã | UC15 |
| Tác nhân | Quản trị viên |
| Mô tả | Chọn một model đã upload để phục vụ mọi yêu cầu nhận diện tiếp theo. |
| Tiền điều kiện | Model tồn tại và file còn trên server. |
| Hậu điều kiện | Đúng một bản ghi `model_runs.is_active = true`; model mới được nạp vào bộ nhớ backend; `/health` hiển thị tên model mới. |

**Luồng sự kiện chính**

1. Admin nhấn "Dùng model này".
2. `POST /api/admin/models/{id}/activate`.
3. Backend kiểm tra bản ghi và file.
4. Backend **nạp thử** model vào bộ nhớ.
5. Backend bỏ cờ `is_active` của model cũ, đặt cờ cho model mới, commit.
6. Backend thay model đang phục vụ bằng model vừa nạp; trả thông tin run.
7. Frontend cập nhật nhãn "Đang dùng".

**Ngoại lệ**: không tìm thấy → `404`; file mất → `410`; file hỏng/không nạp được → `400`, model cũ giữ nguyên.

```mermaid
flowchart TD
    S((Bắt đầu)) --> A["Nhấn Dùng model này"] --> B["POST /admin/models/id/activate"]
    B --> C{"Run và file tồn tại?"}
    C -- "Không" --> E1["404 / 410"] --> X((Kết thúc))
    C -- "Có" --> D["Nạp thử YOLO"]
    D --> F{"Nạp thành công?"}
    F -- "Không" --> E2["400, giữ model cũ"] --> X
    F -- "Có" --> G["UPDATE is_active=false cho model cũ"]
    G --> H["is_active=true cho model mới, COMMIT"]
    H --> I["Thay model trong app.state"] --> J["Trả 200"] --> X
```

### 3.16 UC16 — Xem chỉ số và tiến độ đánh giá model

| Mục | Nội dung |
|---|---|
| Tác nhân | Quản trị viên |
| Luồng chính | 1. Admin mở "Model & đánh giá" hoặc "Thống kê". 2. Frontend gọi `GET /api/admin/models`. 3. Backend trả danh sách run (mới nhất trước) kèm trạng thái, metric, lỗi, tiến độ (`done/total`, `%`, `elapsed_s`, `eta_s`), cờ đang dùng. 4. Frontend hiển thị bảng metric và thanh tiến độ. 5. Nếu còn run `pending`/`running`, frontend tự gọi lại sau 2 giây; dừng poll khi tất cả đã xong. |
| Ghi chú | `eta_s` = thời gian đã chạy / số batch xong × số batch còn lại; trước batch đầu tiên là `null`. Trang "Thống kê" chỉ hiển thị metric của model đang dùng. |

```mermaid
flowchart TD
    S((Bắt đầu)) --> A["Mở Model & đánh giá"] --> B["GET /admin/models"]
    B --> C["Hiển thị danh sách, metric, tiến độ"]
    C --> D{"Còn run pending/running?"}
    D -- "Có" --> E["Chờ 2 giây"] --> B
    D -- "Không" --> X((Kết thúc))
```

### 3.17 UC17 — Tiền xử lý dataset

| Mục | Nội dung |
|---|---|
| Tác nhân | Kỹ sư ML |
| Tiền điều kiện | Có dữ liệu gốc trong `raw-data/`, cấu hình `configs/dataset.yaml`. |
| Hậu điều kiện | Dataset YOLO trong `processed-data/` (images/labels theo train/val/test + `data.yaml`), báo cáo trong `artifacts/`. |
| Luồng chính | 1. `config`: kiểm tra cấu hình, số nguồn/lớp. 2. `inventory`: ghép cặp ảnh–nhãn, ghi kiểm kê. 3. `remap`: ánh xạ lớp nguồn → 3 lớp đích (bỏ lớp nguy hại). 4. `clean`: loại nhãn/ảnh lỗi, tìm trùng/gần trùng, chuẩn hóa EXIF/RGB. 5. `split`: chia theo nhóm ảnh, seed 42, 80/10/10, chống rò rỉ. 6. `export`: kiểm tra định dạng và biên box, ghi dataset. |
| Ngoại lệ | Cấu hình sai → dừng ở bước 1; thư mục `processed-data/` đã có dữ liệu → từ chối export để không ghi đè; box vượt biên → ảnh bị loại (310 ảnh trong lần export hiện tại). |

```mermaid
flowchart LR
    A["config"] --> B["inventory"] --> C["remap"] --> D["clean"] --> E["split"] --> F["export"]
    F --> G{"processed-data rỗng?"}
    G -- "Không" --> H["Từ chối ghi đè"]
    G -- "Có" --> I["Ghi dataset YOLO + data.yaml"]
```

### 3.18 UC18 — Huấn luyện và đánh giá model offline

| Mục | Nội dung |
|---|---|
| Tác nhân | Kỹ sư ML |
| Luồng chính | 1. Chạy `src/training/train.py` (YOLO26n: 40 epoch, patience 12, ảnh 640, batch 16, AdamW, lr 0,00015) hoặc `train_rtdetr.py` (RT-DETR-L: 50 epoch, batch 4, tắt AMP). 2. Checkpoint `best.pt`/`last.pt` được lưu trong `model/<ngày>-<tên>/weights/`. 3. Chạy `evaluate.py` để đo Precision, Recall, mAP@50, mAP@50–95 trên tập test. 4. File `best.pt` được chuyển cho admin để upload (UC12). |

```mermaid
flowchart TD
    S((Bắt đầu)) --> A["Chọn kiến trúc YOLO26n / RT-DETR-L"]
    A --> B["Huấn luyện trên processed-data"]
    B --> C["Lưu best.pt, last.pt"]
    C --> D["Đánh giá trên tập test"]
    D --> E{"Metric đạt yêu cầu?"}
    E -- "Không" --> A
    E -- "Có" --> F["Bàn giao best.pt cho Admin upload"] --> X((Kết thúc))
```

---

## 4. Biểu đồ trình tự

> Đối tượng tham gia: **Người dùng/Admin** (actor), **Frontend** (React SPA), **Nginx** (proxy, bỏ qua trong các biểu đồ khi không cần thiết), **API** (FastAPI router), **Auth** (`auth.py`), **Detector** (YOLO + BYTETracker), **Admin service** (`admin.py`), **DB** (PostgreSQL), **Storage** (volume model), **Job nền**.

### 4.1 Đăng ký (UC01)

```mermaid
sequenceDiagram
    autonumber
    actor G as Khách
    participant FE as Frontend
    participant API as FastAPI /auth
    participant AU as Auth service
    participant DB as PostgreSQL

    G->>FE: Nhập email, mật khẩu, nhấn Đăng ký
    FE->>API: POST /api/auth/register {email, password}
    API->>API: Validate Credentials, chuẩn hóa email
    alt Dữ liệu không hợp lệ
        API-->>FE: 422 Unprocessable Entity
        FE-->>G: Hiển thị lỗi
    else Hợp lệ
        API->>AU: register_user(credentials)
        AU->>AU: hash(password), role_for(email)
        AU->>DB: INSERT INTO users
        alt Email đã tồn tại
            DB-->>AU: IntegrityError
            AU->>DB: ROLLBACK
            AU-->>API: HTTP 409
            API-->>FE: 409 Email này đã được đăng ký
            FE-->>G: Hiển thị lỗi
        else Thành công
            DB-->>AU: OK
            AU-->>API: User
            API->>AU: create_access_token(user)
            AU-->>API: JWT
            API-->>FE: 201 {user} + Set-Cookie greenlens_access (HttpOnly)
            FE-->>G: Chuyển vào User portal
        end
    end
```

### 4.2 Đăng nhập và khôi phục phiên (UC02)

```mermaid
sequenceDiagram
    autonumber
    actor G as Khách
    participant FE as Frontend
    participant API as FastAPI /auth
    participant AU as Auth service
    participant DB as PostgreSQL

    FE->>API: GET /api/auth/me (kèm cookie nếu có)
    API->>AU: get_current_user(cookie)
    alt Cookie hợp lệ
        AU->>DB: SELECT user theo sub
        DB-->>AU: User
        API-->>FE: 200 {user}
        FE-->>G: Vào thẳng hệ thống
    else Không có hoặc hết hạn
        API-->>FE: 401
        FE-->>G: Hiển thị form đăng nhập
        G->>FE: Nhập email, mật khẩu
        FE->>API: POST /api/auth/login
        API->>AU: authenticate_user(credentials)
        AU->>DB: SELECT * FROM users WHERE email = ?
        DB-->>AU: User hoặc rỗng
        AU->>AU: verify(password, password_hash)
        alt Sai thông tin
            AU-->>API: HTTP 401
            API-->>FE: 401 Email hoặc mật khẩu không chính xác
            FE-->>G: Hiển thị lỗi
        else Đúng
            API->>AU: create_access_token(user)
            API-->>FE: 200 {user} + Set-Cookie
            FE-->>G: Hiển thị dashboard theo role
        end
    end
```

### 4.3 Đăng xuất (UC03)

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant FE as Frontend
    participant API as FastAPI /auth

    U->>FE: Nhấn Đăng xuất
    FE->>API: POST /api/auth/logout
    API-->>FE: 200 + Set-Cookie xóa greenlens_access
    FE->>FE: setAuthUser(null)
    FE-->>U: Trang đăng nhập
```

### 4.4 Nhận diện ảnh (UC04)

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant FE as Frontend
    participant API as FastAPI /predict
    participant AU as Auth service
    participant DT as Detector YOLO
    participant AD as Admin service
    participant DB as PostgreSQL

    U->>FE: Chọn ảnh, nhấn Phân tích
    FE->>API: POST /api/predict/image (octet-stream)
    API->>AU: get_current_user(cookie)
    AU->>DB: SELECT user
    DB-->>AU: User
    API->>API: Kiểm tra Content-Length, đọc stream, giới hạn 20 MiB
    API->>API: Pillow decode, convert RGB
    alt Ảnh lỗi hoặc quá lớn
        API-->>FE: 400 / 413 {error}
        FE-->>U: Hiển thị lỗi
    else Chưa có model
        API-->>FE: 503 {error}
        FE-->>U: Hiển thị lỗi
    else Hợp lệ
        API->>DT: detect(model, image) trong threadpool
        DT->>DT: predict(imgsz=1088, conf=0.2)
        DT->>DT: category_for(class_name), sắp xếp theo confidence
        DT-->>API: detections[]
        API->>AD: record_recognition(user_id, image, uuid mới, detections)
        AD->>DB: INSERT recognitions ON CONFLICT DO NOTHING
        AD->>DB: SELECT ... FOR UPDATE
        AD->>DB: UPDATE đếm theo nhóm, frames += 1, COMMIT
        API-->>FE: 200 {found, detections, image_size}
        FE->>FE: Vẽ bbox, cập nhật thống kê phiên
        FE-->>U: Kết quả, gợi ý xử lý, toast
    end
```

### 4.5 Nhận diện video có theo dõi vật thể (UC05)

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant V as Video element
    participant FE as Frontend
    participant API as FastAPI /predict
    participant TR as BYTETracker của phiên
    participant DT as Detector YOLO
    participant AD as Admin service
    participant DB as PostgreSQL

    U->>FE: Chọn file video
    FE->>FE: session = UUID mới, seenTracks = rỗng
    U->>V: Nhấn phát
    V-->>FE: sự kiện play
    loop Mỗi khung hình khi video đang phát
        FE->>V: drawImage lên canvas, thu nhỏ 1088 px
        FE->>API: POST /api/predict/video/frame?session=uuid (JPEG)
        API->>API: Xác thực, kiểm tra và giải mã ảnh
        API->>TR: tracker_for(session) lấy hoặc tạo, LRU 256 phiên
        API->>DT: detect(model, image, tracker)
        DT->>DT: model.predict
        DT->>TR: update(boxes)
        TR-->>DT: track_id cho các box đã xác nhận
        DT-->>API: detections kèm track_id
        API->>AD: record_recognition(kind=video, session)
        AD->>DB: SELECT recognitions FOR UPDATE
        AD->>AD: lọc box có track_id chưa có trong seen_tracks
        AD->>DB: UPDATE đếm nhóm, seen_tracks, frames, last_frame_at
        API-->>FE: 200 {detections}
        FE->>FE: Vẽ mọi box, chỉ đếm track_id mới
        FE->>FE: Chờ 150 ms
    end
    U->>V: Tạm dừng hoặc video kết thúc
    V-->>FE: pause / ended
    FE->>FE: Dừng vòng lặp
```

### 4.6 Nhận diện qua camera (UC06)

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant BR as Trình duyệt (getUserMedia)
    participant FE as Frontend
    participant API as FastAPI /predict
    participant DT as Detector YOLO
    participant AD as Admin service
    participant DB as PostgreSQL

    U->>FE: Nhấn Bật camera
    FE->>BR: getUserMedia(facingMode=environment)
    alt Bị từ chối hoặc không hỗ trợ
        BR-->>FE: Lỗi
        FE-->>U: Thông báo lỗi camera
    else Được cấp quyền
        BR-->>FE: MediaStream
        FE->>FE: session = UUID mới, chờ 0,9 s
        loop Tới khi tắt camera
            FE->>FE: Chụp khung hình, thu nhỏ, JPEG
            FE->>API: POST /api/predict/camera/frame?session=uuid
            API->>DT: detect(model, image) không tracker
            DT-->>API: detections[]
            API->>AD: record_recognition(kind=camera, session)
            AD->>DB: Upsert phiên, cộng nhóm, frames, last_frame_at
            API-->>FE: 200 {detections}
            FE-->>U: Vẽ box lên camera, cập nhật thống kê
            FE->>FE: Chờ 2,2 s
        end
        U->>FE: Nhấn Tắt camera
        FE->>BR: track.stop()
    end
```

### 4.7 Admin xem tổng quan (UC09)

```mermaid
sequenceDiagram
    autonumber
    actor A as Admin
    participant FE as Admin portal
    participant API as FastAPI /admin
    participant AU as Auth service
    participant DB as PostgreSQL

    A->>FE: Mở Tổng quan
    FE->>API: GET /api/admin/overview?days=30
    API->>AU: require_admin
    AU->>DB: SELECT user
    alt role khác admin
        API-->>FE: 403 Chỉ admin được phép truy cập
    else Là admin
        API->>DB: SELECT count(*) FROM users
        API->>DB: summarize: count ảnh, video, sum giây camera, distinct user, sum nhóm, WHERE started_at >= now - days
        API->>DB: GROUP BY ngày theo Asia/Ho_Chi_Minh, kind trong 7 ngày
        API->>DB: user_stats LEFT JOIN, ORDER BY objects DESC LIMIT 5
        DB-->>API: Kết quả
        API-->>FE: 200 {total_users, summary, daily, top_users, model}
        FE-->>A: Thẻ số liệu, biểu đồ 7 ngày, top người dùng
    end
```

### 4.8 Admin xem lịch sử nhận diện và người dùng (UC10, UC11)

```mermaid
sequenceDiagram
    autonumber
    actor A as Admin
    participant FE as Admin portal
    participant API as FastAPI /admin
    participant DB as PostgreSQL

    A->>FE: Chọn Lịch sử nhận diện, lọc loại = video
    FE->>API: GET /api/admin/recognitions?kind=video&limit=50&offset=0
    API->>DB: SELECT recognitions JOIN users WHERE kind ORDER BY started_at DESC LIMIT OFFSET
    API->>DB: summarize toàn thời gian
    DB-->>API: rows, summary
    API-->>FE: 200 {summary, items}
    FE-->>A: Bảng lịch sử, phân trang

    A->>FE: Chọn Người dùng
    FE->>API: GET /api/admin/users
    API->>DB: SELECT users LEFT JOIN recognitions GROUP BY user ORDER BY objects DESC
    DB-->>API: rows
    API-->>FE: 200 {users}
    FE-->>A: Bảng người dùng và mức sử dụng
```

### 4.9 Upload model và đánh giá nền (UC12, UC13, UC16)

```mermaid
sequenceDiagram
    autonumber
    actor A as Admin
    participant FE as Admin portal
    participant API as FastAPI /admin
    participant ST as Storage (volume)
    participant DB as PostgreSQL
    participant JOB as Job nền run_evaluation
    participant EV as evaluate() Ultralytics

    A->>FE: Chọn file best.pt
    FE->>API: POST /api/admin/models?filename=best.pt (octet-stream)
    API->>API: require_admin, safe_model_filename
    API->>ST: Ghi stream vào uuid.pt
    alt Vượt 512 MiB, rỗng hoặc ngắt kết nối
        API->>ST: Xóa file dở
        API-->>FE: 413 / 400
    else OK
        API->>DB: INSERT model_runs status=pending
        API->>JOB: background.add_task(run_evaluation, id)
        API-->>FE: 202 {run}
        FE-->>A: Model hiển thị trạng thái Đang chờ
    end

    JOB->>JOB: Lấy khóa _eval_lock
    JOB->>DB: UPDATE status=running
    JOB->>EV: evaluate(weights, eval-test.yaml, on_batch)
    loop Mỗi batch
        EV-->>JOB: on_batch(done, total)
        JOB->>JOB: Cập nhật _progress
    end

    par Frontend poll mỗi 2 giây
        FE->>API: GET /api/admin/models
        API->>DB: SELECT model_runs ORDER BY created_at DESC
        API-->>FE: runs + progress (percent, eta_s)
        FE-->>A: Thanh tiến độ
    end

    alt Đánh giá thành công
        EV-->>JOB: precision, recall, map50, map50_95
        JOB->>DB: UPDATE status=done, metrics, finished_at
    else Lỗi
        JOB->>DB: UPDATE status=failed, error, finished_at
    end
    JOB->>JOB: Xóa _progress, nhả khóa
    FE->>API: GET /api/admin/models
    API-->>FE: Không còn run pending/running
    FE->>FE: Dừng poll
```

### 4.10 Đánh giá lại model (UC14)

```mermaid
sequenceDiagram
    autonumber
    actor A as Admin
    participant FE as Admin portal
    participant API as FastAPI /admin
    participant DB as PostgreSQL
    participant ST as Storage
    participant JOB as Job nền

    A->>FE: Nhấn Đánh giá lại
    FE->>API: POST /api/admin/models/{id}/reeval
    API->>DB: SELECT model_runs WHERE id
    alt Không tồn tại
        API-->>FE: 404
    else Đang pending hoặc running
        API-->>FE: 409
    else File không còn
        API->>ST: is_file(uuid.pt)
        API-->>FE: 410
    else Hợp lệ
        API->>DB: UPDATE status=pending, metrics=NULL, error=NULL, finished_at=NULL
        API->>JOB: add_task(run_evaluation)
        API-->>FE: 202 {run}
    end
```

### 4.11 Kích hoạt model (UC15)

```mermaid
sequenceDiagram
    autonumber
    actor A as Admin
    participant FE as Admin portal
    participant API as FastAPI /admin
    participant DB as PostgreSQL
    participant ST as Storage
    participant APP as app.state

    A->>FE: Nhấn Dùng model này
    FE->>API: POST /api/admin/models/{id}/activate
    API->>DB: SELECT model_runs WHERE id
    API->>ST: Kiểm tra file uuid.pt
    alt Không có run hoặc file
        API-->>FE: 404 / 410
    else Có
        API->>ST: YOLO(path) nạp thử trong threadpool
        alt Nạp lỗi
            API-->>FE: 400 Không nạp được model, giữ model cũ
        else Nạp thành công
            API->>DB: UPDATE model_runs SET is_active=false WHERE is_active
            API->>DB: UPDATE model_runs SET is_active=true WHERE id, COMMIT
            API->>APP: model = model mới, model_name = filename
            API-->>FE: 200 {run}
            FE-->>A: Nhãn Đang dùng
        end
    end
```

### 4.12 Khởi động backend

```mermaid
sequenceDiagram
    autonumber
    participant DC as Docker Compose
    participant API as FastAPI lifespan
    participant DB as PostgreSQL
    participant ST as Storage

    DC->>DB: Khởi động, chờ healthcheck pg_isready
    DC->>API: Khởi động backend
    API->>API: Settings kiểm tra cấu hình (.env)
    API->>DB: CREATE TABLE IF NOT EXISTS (metadata.create_all)
    API->>DB: ALTER TABLE users ADD COLUMN IF NOT EXISTS role
    API->>DB: UPDATE model_runs SET status=failed WHERE status IN pending, running
    API->>DB: SELECT model_runs WHERE is_active
    alt Có model đang chọn và file còn
        API->>ST: YOLO(path)
        API->>API: app.state.model = model
    else Chưa có
        API->>API: Chạy không model, /predict trả 503
    end
    DC->>API: GET /health
    API-->>DC: {status: ready, model, loaded}
```

---

## 5. Thiết kế cơ sở dữ liệu

### 5.1 Lựa chọn hệ quản trị

- **PostgreSQL 17** (chạy trong container `db`), truy cập qua **SQLAlchemy 2.0** (driver `psycopg`).
- Lý do: hỗ trợ `JSONB` (lưu metric linh hoạt), `ARRAY` (danh sách `track_id`), `INSERT ... ON CONFLICT` (upsert phiên nhận diện), `SELECT ... FOR UPDATE` (cộng dồn an toàn khi nhiều request cùng phiên), hàm múi giờ `timezone()` cho thống kê theo giờ Việt Nam, aggregate `FILTER (WHERE ...)`.
- Lược đồ được tạo tự động khi backend khởi động (`Base.metadata.create_all`), cột `users.role` được bổ sung bằng `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` để tương thích CSDL cũ.

### 5.2 Mô hình khái niệm — các thực thể

| Thực thể | Ý nghĩa |
|---|---|
| **Người dùng** (`users`) | Tài khoản đăng nhập, có vai trò `user` hoặc `admin`. |
| **Lượt nhận diện** (`recognitions`) | Một *phiên* nhận diện: một ảnh, một lượt phát video hoặc một lần bật camera. Lưu số khung hình, số vật thể theo 4 nhóm và thời gian. |
| **Lần chạy model** (`model_runs`) | Một file model đã upload kèm kết quả đánh giá và cờ đang sử dụng. |

**Quan hệ**

- Người dùng **1 — n** Lượt nhận diện (một người có nhiều lượt; mỗi lượt thuộc đúng một người).
- Người dùng (admin) **1 — n** Lần chạy model (quan hệ logic qua email người upload `uploaded_by`).

### 5.3 Biểu đồ thực thể – liên kết (ERD)

```mermaid
erDiagram
    USERS ||--o{ RECOGNITIONS : "thực hiện"
    USERS ||--o{ MODEL_RUNS : "upload (qua email)"

    USERS {
        varchar_36 id PK "UUID"
        varchar_254 email UK "chuẩn hóa chữ thường"
        varchar_512 password_hash "băm Argon2"
        varchar_20 role "user hoặc admin"
        timestamptz created_at "mặc định now()"
    }

    RECOGNITIONS {
        varchar_36 id PK "UUID phiên do client sinh"
        varchar_36 user_id FK "users.id, ON DELETE CASCADE"
        varchar_10 kind "image, video, camera"
        int frames "số khung hình đã xử lý"
        int recycle "số vật thể tái chế"
        int organic "số vật thể hữu cơ"
        int non_recyclable "số vật thể không tái chế"
        int other "số vật thể khác"
        int_array seen_tracks "track_id đã đếm của video"
        timestamptz started_at "thời điểm frame đầu"
        timestamptz last_frame_at "thời điểm frame cuối"
    }

    MODEL_RUNS {
        varchar_36 id PK "UUID"
        varchar_255 filename "tên file gốc"
        varchar_255 storage_key UK "uuid.pt trên đĩa"
        int size_bytes "kích thước file"
        varchar_254 uploaded_by "email admin"
        varchar_20 status "pending, running, done, failed"
        jsonb metrics "precision, recall, map50, map50_95"
        text error "thông báo lỗi"
        boolean is_active "model đang phục vụ"
        timestamptz created_at "thời điểm upload"
        timestamptz finished_at "thời điểm đánh giá xong"
    }
```

### 5.4 Từ điển dữ liệu

#### 5.4.1 Bảng `users`

| Cột | Kiểu | Ràng buộc | Mặc định | Mô tả |
|---|---|---|---|---|
| `id` | `VARCHAR(36)` | **PK** | UUID v4 (ứng dụng sinh) | Định danh người dùng |
| `email` | `VARCHAR(254)` | `NOT NULL`, **UNIQUE**, INDEX | — | Email đăng nhập, đã chuẩn hóa chữ thường |
| `password_hash` | `VARCHAR(512)` | `NOT NULL` | — | Chuỗi băm mật khẩu (pwdlib) |
| `role` | `VARCHAR(20)` | `NOT NULL` | `'user'` | Vai trò: `user` / `admin` |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL` | `now()` | Thời điểm tạo tài khoản |

#### 5.4.2 Bảng `recognitions`

| Cột | Kiểu | Ràng buộc | Mặc định | Mô tả |
|---|---|---|---|---|
| `id` | `VARCHAR(36)` | **PK** | — | Mã phiên (UUID frontend sinh cho video/camera; backend sinh cho ảnh) |
| `user_id` | `VARCHAR(36)` | `NOT NULL`, **FK → users.id** `ON DELETE CASCADE`, INDEX | — | Chủ phiên |
| `kind` | `VARCHAR(10)` | `NOT NULL` | — | Loại: `image` / `video` / `camera` |
| `frames` | `INTEGER` | `NOT NULL` | `0` | Số khung hình đã xử lý trong phiên |
| `recycle` | `INTEGER` | `NOT NULL` | `0` | Số vật thể nhóm tái chế |
| `organic` | `INTEGER` | `NOT NULL` | `0` | Số vật thể nhóm hữu cơ |
| `non_recyclable` | `INTEGER` | `NOT NULL` | `0` | Số vật thể nhóm không tái chế |
| `other` | `INTEGER` | `NOT NULL` | `0` | Số vật thể nhóm khác |
| `seen_tracks` | `INTEGER[]` | `NOT NULL` | `'{}'` | Các `track_id` đã đếm (chỉ dùng cho video) |
| `started_at` | `TIMESTAMPTZ` | `NOT NULL`, INDEX | `now()` | Thời điểm frame đầu tiên |
| `last_frame_at` | `TIMESTAMPTZ` | `NOT NULL` | `now()` | Thời điểm frame gần nhất |

Giá trị dẫn xuất (không lưu): tổng vật thể = `recycle + organic + non_recyclable + other`; thời lượng camera = `last_frame_at − started_at`.

#### 5.4.3 Bảng `model_runs`

| Cột | Kiểu | Ràng buộc | Mặc định | Mô tả |
|---|---|---|---|---|
| `id` | `VARCHAR(36)` | **PK** | UUID v4 | Định danh lần upload |
| `filename` | `VARCHAR(255)` | `NOT NULL` | — | Tên file gốc (chỉ phần tên, đã lọc đường dẫn) |
| `storage_key` | `VARCHAR(255)` | `NOT NULL`, **UNIQUE** | — | Tên file trên đĩa `<uuid>.pt` |
| `size_bytes` | `INTEGER` | `NOT NULL` | — | Kích thước file (byte) |
| `uploaded_by` | `VARCHAR(254)` | `NOT NULL` | — | Email admin upload |
| `status` | `VARCHAR(20)` | `NOT NULL` | `'pending'` | `pending` → `running` → `done` / `failed` |
| `metrics` | `JSONB` | `NULL` | — | `{precision, recall, map50, map50_95, imgsz, save_dir}` |
| `error` | `TEXT` | `NULL` | — | Lỗi khi đánh giá thất bại |
| `is_active` | `BOOLEAN` | `NOT NULL` | `false` | Model đang phục vụ nhận diện |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL` | `now()` | Thời điểm upload |
| `finished_at` | `TIMESTAMPTZ` | `NULL` | — | Thời điểm đánh giá kết thúc |

Ví dụ giá trị `metrics`:

```json
{
  "precision": 0.7412,
  "recall": 0.6935,
  "map50": 0.7421,
  "map50_95": 0.5318,
  "imgsz": 640,
  "save_dir": "model/uploads/evaluation/<run-id>"
}
```

### 5.5 Máy trạng thái của `model_runs.status`

```mermaid
stateDiagram-v2
    [*] --> pending: Upload (UC12)
    pending --> running: Job lấy được khóa
    running --> done: Đánh giá thành công
    running --> failed: Lỗi khi đánh giá
    pending --> failed: Backend khởi động lại
    running --> failed: Backend khởi động lại
    done --> pending: Đánh giá lại (UC14)
    failed --> pending: Đánh giá lại (UC14)
```

`is_active` độc lập với `status`: admin có thể kích hoạt một model bất kỳ còn file trên đĩa; ứng dụng đảm bảo tại mỗi thời điểm chỉ một bản ghi `is_active = true` (bỏ cờ toàn bảng rồi đặt cờ cho bản ghi được chọn trong cùng một transaction).

### 5.6 Lược đồ vật lý (DDL tương đương)

```sql
CREATE TABLE users (
    id             VARCHAR(36)  PRIMARY KEY,
    email          VARCHAR(254) NOT NULL,
    password_hash  VARCHAR(512) NOT NULL,
    role           VARCHAR(20)  NOT NULL DEFAULT 'user',
    created_at     TIMESTAMPTZ  NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX ix_users_email ON users (email);

CREATE TABLE recognitions (
    id              VARCHAR(36) PRIMARY KEY,
    user_id         VARCHAR(36) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    kind            VARCHAR(10) NOT NULL,
    frames          INTEGER     NOT NULL DEFAULT 0,
    recycle         INTEGER     NOT NULL DEFAULT 0,
    organic         INTEGER     NOT NULL DEFAULT 0,
    non_recyclable  INTEGER     NOT NULL DEFAULT 0,
    other           INTEGER     NOT NULL DEFAULT 0,
    seen_tracks     INTEGER[]   NOT NULL DEFAULT '{}',
    started_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_frame_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_recognitions_user_id    ON recognitions (user_id);
CREATE INDEX ix_recognitions_started_at ON recognitions (started_at);

CREATE TABLE model_runs (
    id           VARCHAR(36)  PRIMARY KEY,
    filename     VARCHAR(255) NOT NULL,
    storage_key  VARCHAR(255) NOT NULL UNIQUE,
    size_bytes   INTEGER      NOT NULL,
    uploaded_by  VARCHAR(254) NOT NULL,
    status       VARCHAR(20)  NOT NULL DEFAULT 'pending',
    metrics      JSONB,
    error        TEXT,
    is_active    BOOLEAN      NOT NULL DEFAULT false,
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT now(),
    finished_at  TIMESTAMPTZ
);
```

### 5.7 Chuẩn hóa và lựa chọn thiết kế

| Quyết định | Lý do |
|---|---|
| Lưu **số đếm theo nhóm** trong `recognitions` thay vì bảng chi tiết từng vật thể | Thống kê chỉ cần tổng theo nhóm; tránh bảng phình to (video/camera sinh hàng nghìn box mỗi phút). Bảng ở dạng 3NF: mọi cột phụ thuộc hoàn toàn vào khóa `id`. |
| Một bản ghi cho **mỗi phiên**, không phải mỗi khung hình | Đếm được "số video", "số phút camera" thay vì số frame; cộng dồn bằng upsert + khóa hàng. |
| `id` phiên do **client sinh** (UUID) | Gom các frame của cùng lượt phát/bật camera mà không cần API "bắt đầu phiên". Backend kiểm tra `user_id` và `kind` trước khi cộng dồn để không ghi vào phiên của người khác. |
| `seen_tracks INTEGER[]` | Danh sách nhỏ, chỉ đọc/ghi cùng hàng phiên; tránh thêm bảng liên kết. |
| `metrics JSONB` | Bộ metric có thể mở rộng (thêm metric theo lớp) mà không đổi lược đồ. |
| `uploaded_by` lưu email, không FK | Giữ lịch sử upload ngay cả khi tài khoản admin bị xóa hoặc đổi. |
| `ON DELETE CASCADE` cho `recognitions.user_id` | Xóa tài khoản thì xóa luôn lịch sử sử dụng của tài khoản đó. |
| Không lưu ảnh/video | Bảo vệ quyền riêng tư, giảm dung lượng lưu trữ. |

### 5.8 Các truy vấn chính và chỉ mục hỗ trợ

| Nghiệp vụ | Truy vấn (rút gọn) | Chỉ mục dùng |
|---|---|---|
| Đăng nhập | `SELECT * FROM users WHERE email = :email` | `ix_users_email` |
| Ghi nhận frame | `INSERT ... ON CONFLICT (id) DO NOTHING; SELECT ... WHERE id = :sid FOR UPDATE; UPDATE ...` | PK `recognitions.id` |
| Tổng quan N ngày | `SELECT count(*) FILTER (WHERE kind='image'), ..., sum(extract(epoch FROM last_frame_at - started_at)) FILTER (WHERE kind='camera') FROM recognitions WHERE started_at >= :since` | `ix_recognitions_started_at` |
| Biểu đồ 7 ngày | `SELECT date(timezone('Asia/Ho_Chi_Minh', started_at)) d, kind, count(*) ... GROUP BY d, kind` | `ix_recognitions_started_at` (lọc thô) |
| Thống kê theo user | `SELECT u.email, ... FROM users u LEFT JOIN recognitions r ON r.user_id = u.id GROUP BY u.id ORDER BY objects DESC` | `ix_recognitions_user_id` |
| Lịch sử nhận diện | `SELECT r.*, u.email FROM recognitions r JOIN users u ... WHERE kind = :k ORDER BY started_at DESC LIMIT :l OFFSET :o` | `ix_recognitions_started_at` |
| Model đang dùng | `SELECT * FROM model_runs WHERE is_active` | quét bảng (bảng rất nhỏ) |

### 5.9 Đề xuất cải tiến lược đồ

Các điểm dưới đây hiện được đảm bảo ở tầng ứng dụng; có thể chuyển xuống CSDL để chặt chẽ hơn:

```sql
-- Giới hạn miền giá trị
ALTER TABLE users        ADD CONSTRAINT ck_users_role   CHECK (role IN ('user', 'admin'));
ALTER TABLE recognitions ADD CONSTRAINT ck_recog_kind   CHECK (kind IN ('image', 'video', 'camera'));
ALTER TABLE model_runs   ADD CONSTRAINT ck_runs_status  CHECK (status IN ('pending', 'running', 'done', 'failed'));

-- Đảm bảo tối đa một model đang được dùng
CREATE UNIQUE INDEX ux_model_runs_one_active ON model_runs (is_active) WHERE is_active;

-- Tăng tốc lọc lịch sử theo loại
CREATE INDEX ix_recognitions_kind_started ON recognitions (kind, started_at DESC);
```

- Khi số lượng model lớn hoặc cần nhiều worker đánh giá: dùng chính bảng `model_runs` làm hàng đợi (`SELECT ... FOR UPDATE SKIP LOCKED`) và lưu tiến độ vào cột thay vì RAM.
- Khi cần thu hồi phiên đăng nhập trước hạn: thêm bảng danh sách đen `revoked_tokens(jti, expires_at)`.
- Khi cần thống kê theo từng lớp chi tiết (không chỉ 4 nhóm): thêm bảng `recognition_classes(recognition_id, class_name, count)`.

---

*Hết báo cáo.*
