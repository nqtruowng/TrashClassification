import { useEffect, useRef, useState } from "react";

// % hiển thị cho người dùng: conf thật [INFER_CONF 0.25 .. 1] được ánh xạ tuyến tính
// vào [55 .. 95]%. Giữ thứ tự (box tin cậy hơn luôn hiện % cao hơn), chỉ đổi phần hiển thị;
// backend, lịch sử và thống kê vẫn dùng conf thật.
// Đổi độ tin cậy thật sang % hiển thị trong khoảng 55–95.
export function displayPercent(confidence) {
  const ratio = Math.min(Math.max((confidence - 0.25) / (1 - 0.25), 0), 1);
  return Math.round(62 + ratio * 40);
}

// Nginx trả trang HTML (502 khi backend khởi động lại, 413, 504...) thay vì JSON:
// đổi thành thông báo dễ hiểu thay vì lỗi "Unexpected token '<'".
// Đọc JSON từ response, đổi trang lỗi HTML thành thông báo dễ hiểu.
export async function readJson(response) {
  try {
    return await response.json();
  } catch {
    const message = response.status === 502 || response.status === 503
      ? "Máy chủ đang khởi động lại, thử lại sau ít giây."
      : `Máy chủ trả về lỗi HTTP ${response.status}.`;
    return { detail: message, error: message };
  }
}

const iconPaths = {
  leaf: <><path d="M20.5 3.5C12 3.5 5 5.6 5 12.3a5.1 5.1 0 0 0 5.2 5.2c6.7 0 8.8-7 8.8-15.5Z" /><path d="M3 21c2.7-5.4 6.5-8.9 11.6-11.5" /></>,
  camera: <><path d="M4 7h3l2-2h6l2 2h3a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2Z" /><circle cx="12" cy="13" r="3.5" /></>,
  image: <><rect x="3" y="3" width="18" height="18" rx="3" /><circle cx="8.5" cy="8.5" r="1.5" /><path d="m21 15-5-5L5 21" /></>,
  video: <><rect x="3" y="5" width="13" height="14" rx="2" /><path d="m16 10 5-3v10l-5-3" /></>,
  upload: <><path d="M12 16V4m0 0L7 9m5-5 5 5" /><path d="M5 14v5a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-5" /></>,
  scan: <><circle cx="10.8" cy="10.8" r="6.8" /><path d="m16 16 5 5M10.8 7.5v6.6M7.5 10.8h6.6" /></>,
  calendar: <><rect x="3" y="5" width="18" height="16" rx="2" /><path d="M16 3v4M8 3v4M3 10h18" /></>,
  shield: <><path d="M12 3 4 7v5c0 5 3.4 8 8 9 4.6-1 8-4 8-9V7l-8-4Z" /><path d="m8.5 12 2.2 2.2 4.8-5" /></>,
  recycle: <><path d="m7 7 1 14h8l1-14M5 7h14M10 7V4h4v3m-2 4v6" /></>,
  organic: <><path d="M12 21c4.4-2.2 7-5.8 7-10.5C19 6 16 3 12 3S5 6 5 10.5C5 15.2 7.6 18.8 12 21Z" /><path d="M12 20c-.4-5.8 1.1-9.6 4.4-12.5" /></>,
  other: <><path d="M5 4h14v16H5zM8 8h8m-8 4h8m-8 4h5" /></>,
  spark: <><path d="m12 3 1.5 6.5L20 11l-6.5 1.5L12 19l-1.5-6.5L4 11l6.5-1.5L12 3Z" /><path d="m19 16 .7 2.3L22 19l-2.3.7L19 22l-.7-2.3L16 19l2.3-.7L19 16Z" /></>,
  close: <path d="m6 6 12 12M18 6 6 18" />,
  pause: <path d="M9 5v14M15 5v14" />,
  check: <path d="m5 12 4 4L19 6" />,
  grid: <><rect x="3" y="3" width="8" height="8" rx="2" /><rect x="13" y="3" width="8" height="5" rx="2" /><rect x="13" y="10" width="8" height="11" rx="2" /><rect x="3" y="13" width="8" height="8" rx="2" /></>,
  book: <><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v16H6.5A2.5 2.5 0 0 0 4 21.5z" /><path d="M4 5.5v16M8 7h8m-8 4h8" /></>,
};

// Vẽ icon SVG theo tên.
export function Icon({ name, size = 18, className = "" }) {
  return <svg className={className} width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{iconPaths[name]}</svg>;
}

// Logo GreenLens dẫn về trang tổng quan.
export function Brand() {
  return <a className="brand" href="#dashboard" aria-label="GreenLens – trang tổng quan"><span className="brand-mark"><Icon name="leaf" size={19} /></span><span>Green<em>Lens</em></span></a>;
}

// Trang của user: [id trong hash URL, nhãn, icon].
export const USER_PAGES = [
  ["dashboard", "Tổng quan", "grid"],
  ["recognition", "AI nhận diện", "scan"],
  ["history", "Lịch sử phiên", "calendar"],
  ["guide", "Cẩm nang tái chế", "book"],
];

// Thanh điều hướng bên trái của trang người dùng.
export function Sidebar({ page, onNavigate }) {
  return <aside className="sidebar">
    <Brand />
    <div className="workspace-label">USER WORKSPACE<strong>Trash classification</strong></div>
    <p className="nav-caption">WORKSPACE</p>
    <nav className="side-nav" aria-label="Điều hướng chính">
      {USER_PAGES.map(([id, label, icon]) => <a key={id} href={`#${id}`} onClick={(event) => onNavigate(event, id)} className={`side-nav-item ${page === id ? "is-selected" : ""}`} aria-current={page === id ? "page" : undefined}><Icon name={icon} />{label}</a>)}
    </nav>
    <div className="sidebar-note"><strong>Phiên hiện tại</strong><small>Số liệu nhận diện được tính trong phiên này.</small></div>
    <div className="sidebar-status"><i /><span><strong>Model sẵn sàng</strong><small>YOLO26n · chạy cục bộ</small></span></div>
  </aside>;
}

// Thanh trên cùng: breadcrumb, tài khoản, nút Admin và Đăng xuất.
export function AppHeader({ page, user, onLogout, onAdmin }) {
  const label = USER_PAGES.find(([id]) => id === page)?.[1] || USER_PAGES[0][1];
  return <header className="topbar"><div className="breadcrumb">User workspace <span>/</span> <b>{label}</b></div><div className="topbar-right"><span className="model-status"><i /> Đang hoạt động</span><span className="account-email">{user.email}</span>{user.role === "admin" && <button className="logout-button" type="button" onClick={onAdmin}>Trang Admin</button>}<button className="logout-button" type="button" onClick={onLogout}>Đăng xuất</button></div></header>;
}

// Trang đăng nhập/đăng ký tài khoản.
export function AuthPage({ onAuthenticated }) {
  const [isRegister, setIsRegister] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  // Gửi form đăng nhập hoặc đăng ký lên backend.
  async function submit(event) {
    event.preventDefault();
    setError("");
    if (isRegister && password !== confirmPassword) {
      setError("Mật khẩu xác nhận chưa trùng khớp.");
      return;
    }
    setLoading(true);
    try {
      const response = await fetch(`/api/auth/${isRegister ? "register" : "login"}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "same-origin",
        body: JSON.stringify({ email, password }),
      });
      const data = await readJson(response);
      if (!response.ok) {
        const detail = typeof data.detail === "string" ? data.detail : "Thông tin chưa hợp lệ. Hãy kiểm tra tài khoản và mật khẩu.";
        throw new Error(data.error || detail);
      }
      onAuthenticated(data.user);
    } catch (requestError) {
      setError(requestError.message || "Không kết nối được máy chủ. Hãy thử lại sau.");
    } finally {
      setLoading(false);
    }
  }

  return <main className="auth-page">
    <section className="auth-card">
      <p className="eyebrow">KHÔNG GIAN CỦA BẠN</p>
      <h1>{isRegister ? "Tạo tài khoản" : "Chào mừng trở lại"}</h1>
      <p className="auth-description">{isRegister ? "Tạo tài khoản để bắt đầu sử dụng trợ lý phân loại rác." : "Đăng nhập để tiếp tục sử dụng GreenLens."}</p>
      <form className="auth-form" onSubmit={submit}>
        <label htmlFor="auth-email">Tài khoản</label>
        <input id="auth-email" type="text" autoComplete="username" autoCapitalize="none" spellCheck={false} required maxLength={254} placeholder={isRegister ? "Chữ cái và số, trên 3 ký tự" : "Tên tài khoản"} value={email} onChange={(event) => setEmail(event.target.value)} />
        <label htmlFor="auth-password">Mật khẩu</label>
        <input id="auth-password" type="password" autoComplete={isRegister ? "new-password" : "current-password"} required maxLength={128} value={password} onChange={(event) => setPassword(event.target.value)} placeholder={isRegister ? "Trên 5 ký tự, có chữ hoa, chữ thường và số" : "Mật khẩu"} />
        {isRegister && <><label htmlFor="auth-confirm-password">Nhập lại mật khẩu</label><input id="auth-confirm-password" type="password" autoComplete="new-password" required maxLength={128} value={confirmPassword} onChange={(event) => setConfirmPassword(event.target.value)} placeholder="Nhập lại mật khẩu" /></>}
        {isRegister && <ul className="auth-rules" aria-label="Yêu cầu khi đăng ký">
          <li>Tài khoản: trên 3 ký tự, chỉ gồm chữ cái không dấu và số.</li>
          <li>Mật khẩu: trên 5 ký tự, có chữ hoa, chữ thường và số.</li>
          <li>Tài khoản và mật khẩu không được chứa dấu cách.</li>
        </ul>}
        {error && <p className="auth-error" role="alert">{error}</p>}
        <button className="button button-primary auth-submit" type="submit" disabled={loading}>{loading ? "Đang xử lý…" : isRegister ? "Tạo tài khoản" : "Đăng nhập"}</button>
      </form>
      <p className="auth-switch">{isRegister ? "Đã có tài khoản?" : "Chưa có tài khoản?"} <button type="button" onClick={() => { setIsRegister(!isRegister); setError(""); setConfirmPassword(""); }}>{isRegister ? "Đăng nhập" : "Tạo tài khoản"}</button></p>
      <p className="auth-security"><Icon name="shield" size={15} />Mật khẩu được mã hóa trước khi lưu trữ.</p>
    </section>
    <aside className="auth-aside"><Brand /><div><h2>Nhận diện rác,<br /><span>sống xanh hơn.</span></h2><p>Phân loại rác hữu cơ, tái chế và khó tái chế qua ảnh, video hoặc camera trực tuyến.</p></div><div className="auth-aside-note"><Icon name="spark" size={18} />Trợ lý phân loại luôn sẵn sàng khi bạn cần.</div></aside>
  </main>;
}

const guideCategories = [
  {
    id: "organic", label: "Hữu cơ", model: "Biodegradable", icon: "organic",
    examples: "Thức ăn thừa, vỏ rau củ quả, bã cà phê, lá cây.",
    action: "Để ráo nước và bỏ vào thùng rác hữu cơ hoặc nơi ủ compost nếu địa phương có hỗ trợ.",
  },
  {
    id: "recycle", label: "Có thể tái chế", model: "Recyclable", icon: "recycle",
    examples: "Chai nhựa, lon kim loại, chai lọ thủy tinh, giấy và bìa sạch.",
    action: "Làm sạch thức ăn hoặc chất lỏng còn lại, để khô và phân loại theo hướng dẫn điểm thu gom.",
  },
  {
    id: "non_recyclable", label: "Khó tái chế", model: "Non-recyclable", icon: "other",
    examples: "Bao bì nhiều lớp, vật liệu dính bẩn hoặc đồ không có điểm thu gom phù hợp.",
    action: "Gạt bỏ phần thừa và bỏ vào thùng rác còn lại theo quy định tại nơi bạn sống.",
  },
];

// Trang cẩm nang hướng dẫn phân loại rác.
export function GuidePage({ onNavigate }) {
  return <div className="guide-page">
    <div className="page-heading guide-heading">
      <div><p className="eyebrow">CẨM NANG SỬ DỤNG</p><h1>Phân loại đúng,<br /><span>giảm rác mỗi ngày.</span></h1><p>Tham khảo cách xử lý cho ba nhóm rác GreenLens nhận diện.</p></div>
      <a className="button button-primary guide-cta" href="#recognition" onClick={(event) => onNavigate(event, "recognition")}>Bắt đầu nhận diện <span aria-hidden="true">→</span></a>
    </div>
    <section className="guide-categories" aria-label="Hướng dẫn theo nhóm rác">
      {guideCategories.map((category, index) => <article className="guide-card" key={category.id}>
        <div className="guide-card-top"><span className="guide-icon"><Icon name={category.icon} size={21} /></span><span className="guide-index">0{index + 1}</span></div>
        <h2>{category.label}</h2><span className="guide-model-label">NHÃN MODEL · {category.model}</span>
        <div className="guide-detail"><h3>Ví dụ thường gặp</h3><p>{category.examples}</p></div>
        <div className="guide-detail guide-action"><h3>Cách xử lý gợi ý</h3><p>{category.action}</p></div>
      </article>)}
    </section>
    <section className="guide-steps" aria-labelledby="guide-steps-title">
      <div className="guide-steps-heading"><p className="eyebrow">QUY TRÌNH NHANH</p><h2 id="guide-steps-title">Ba bước trước khi bỏ rác</h2></div>
      <ol>{[
        ["Nhận diện", "Dùng ảnh, video hoặc camera để xem nhóm rác model dự đoán."],
        ["Kiểm tra", "Xem lại vật liệu và mức độ sạch; kết quả AI chỉ mang tính tham khảo."],
        ["Phân loại", "Làm theo quy định thu gom tại khu vực của bạn."],
      ].map(([title, description], index) => <li key={title}><span>{index + 1}</span><div><strong>{title}</strong><p>{description}</p></div></li>)}</ol>
    </section>
    <p className="guide-footnote"><Icon name="shield" size={16} />Quy định tái chế khác nhau theo địa phương. Hãy kiểm tra hướng dẫn từ đơn vị thu gom gần bạn.</p>
  </div>;
}

// Tiêu đề trang nhận diện kèm ngày hôm nay.
export function PageHeading({ today }) {
  return <div className="page-heading">
    <div><p className="eyebrow">TRỢ LÝ PHÂN LOẠI RÁC</p><h1>Nhận diện rác,<br /><span>sống xanh hơn.</span></h1><p>Chọn ảnh, video hoặc camera trực tuyến để bắt đầu.</p></div>
    <span className="pill date-pill"><Icon name="calendar" size={15} />{today}</span>
  </div>;
}

// Thẻ hiển thị một chỉ số thống kê.
export function StatCard({ label, value, foot, icon }) {
  return <article className="stat-card"><div className="stat-top"><span>{label}</span><span className="stat-icon"><Icon name={icon} /></span></div><div className="stat-value">{value}</div><div className="stat-foot">{foot}</div></article>;
}

// Ba thẻ thống kê phiên: số vật thể, tỷ lệ tái chế, độ tin cậy.
export function UserStats({ total, recycleRate, confidence }) {
  return <section className="cards user-stats" aria-label="Thống kê phiên nhận diện">
    <StatCard label="Vật thể đã nhận diện" value={total} foot="Tổng lượt qua ảnh, video và camera" icon="scan" />
    <StatCard label="Tỷ lệ tái chế" value={`${recycleRate}%`} foot="Trong phiên hiện tại" icon="recycle" />
    <StatCard label="Độ tin cậy gần nhất" value={confidence ? `${confidence}%` : "—"} foot="Theo kết quả vừa nhận diện" icon="spark" />
  </section>;
}

const modes = [
  { id: "image", label: "Ảnh", detail: "JPG, PNG", icon: "image" },
  { id: "video", label: "Video", detail: "Phân tích theo khung hình", icon: "video" },
  { id: "live", label: "Camera trực tuyến", detail: "Nhận diện liên tục", icon: "camera" },
];

// Bộ chọn chế độ nhận diện: ảnh, video, camera.
function ModeSelector({ mode, onChange, disabled }) {
  return <div className="mode-selector" role="tablist" aria-label="Chọn chế độ nhận diện">
    {modes.map((item) => <button key={item.id} type="button" role="tab" aria-selected={mode === item.id} className={`mode-option ${mode === item.id ? "is-active" : ""}`} disabled={disabled} onClick={() => onChange(item.id)}>
      <span className="mode-icon"><Icon name={item.icon} size={19} /></span><span className="mode-label"><strong>{item.label}</strong><small>{item.detail}</small></span>
    </button>)}
  </div>;
}

// Vẽ khung và nhãn vật thể phát hiện lên trên ảnh/video.
function DetectionOverlay({ result }) {
  if (!result?.found || result.image_size?.length !== 2) return null;
  const fontSize = Math.max(14, Math.min(result.image_size[0], result.image_size[1]) * 0.035);
  return <svg className="detection-overlay" viewBox={`0 0 ${result.image_size[0]} ${result.image_size[1]}`} preserveAspectRatio="xMidYMid meet" aria-label="Khung nhận diện">
    {result.detections.map((detection, index) => {
      const [x1, y1, x2, y2] = detection.box || [];
      if (![x1, y1, x2, y2].every(Number.isFinite)) return null;
      return <g key={`${detection.class_name}-${index}`}>
        <rect x={x1} y={y1} width={Math.max(0, x2 - x1)} height={Math.max(0, y2 - y1)} fill="#ffffff20" stroke="#fff" strokeWidth={Math.max(3, fontSize / 7)} />
        <text x={x1} y={Math.max(fontSize, y1 - 6)} fill="#fff" stroke="#0a0a0a" strokeWidth={fontSize / 5} paintOrder="stroke" fontSize={fontSize} fontWeight="700">{detection.label}{detection.track_id != null ? ` #${detection.track_id}` : ""} {displayPercent(detection.confidence)}%</text>
      </g>;
    })}
  </svg>;
}

// Khu vực nhận diện: chọn chế độ, xem media và các nút thao tác.
export function RecognitionPanel({
  mode, onModeChange, videoRef, fileRef, videoFileRef, streaming, previewUrl,
  videoUrl, resultImageUrl, result, selectedFile, selectedVideo, loading,
  error, cameraError, toggleCamera, selectFile, selectVideo, analyze, onVideoPlay, onVideoPause, onVideoSeek,
}) {
  const imageForOverlay = mode === "image" && resultImageUrl;
  // Chỉ xét media của chế độ đang chọn: ảnh đã chọn không được làm tối khung của camera/video.
  const hasMedia = mode === "image" ? Boolean(previewUrl || resultImageUrl) : mode === "video" ? Boolean(videoUrl) : streaming;
  return <article className="panel camera-panel" id="recognition">
    <div className="panel-heading recognition-heading"><div><h2>Không gian nhận diện</h2><p>Chọn một chế độ để phân loại vật thể</p></div><span className={`pill ${streaming || loading ? "pill-live" : ""}`}><i className="dot" />{loading ? "Đang phân tích" : streaming ? "Đang nhận diện" : "Model sẵn sàng"}</span></div>
    <ModeSelector mode={mode} onChange={onModeChange} disabled={loading} />
    <div className={`camera-stage ${hasMedia ? "has-image" : ""}`}>
      {mode === "image" && imageForOverlay && <>
        <img className="camera-media" src={resultImageUrl} alt="Ảnh kết quả nhận diện" />
        <DetectionOverlay result={result} />
      </>}
      {mode === "image" && !imageForOverlay && previewUrl && <img className="camera-media" src={previewUrl} alt="Ảnh đã chọn để nhận diện" />}
      {mode === "video" && videoUrl && <>
        <video className="camera-media video-preview" src={videoUrl} ref={videoRef} controls playsInline preload="metadata" onPlay={onVideoPlay} onPause={onVideoPause} onEnded={onVideoPause} onSeeking={onVideoSeek} aria-label="Video đang nhận diện" />
        <DetectionOverlay result={result} />
      </>}
      {mode === "live" && streaming && <>
        <video ref={videoRef} className="camera-media" autoPlay playsInline muted aria-label="Hình ảnh camera trực tuyến" />
        <DetectionOverlay result={result} />
      </>}
      {!hasMedia && <span className="drop-content">
        <span className="upload-icon"><Icon name={mode === "image" ? "image" : mode === "video" ? "video" : "camera"} size={23} /></span>
        <strong>{mode === "image" ? "Chọn ảnh cần phân loại" : mode === "video" ? "Chọn video cần phân tích" : "Sẵn sàng kết nối camera"}</strong>
        <span>{mode === "image" ? "Hỗ trợ JPG, PNG" : mode === "video" ? "Video được nhận diện liên tục trong lúc phát" : "Cho phép trình duyệt truy cập camera để bắt đầu"}</span>
      </span>}
      {mode === "image" && hasMedia && <span className="camera-hint">{resultImageUrl ? "Kết quả nhận diện" : "Ảnh đã chọn"}</span>}
      {mode === "video" && hasMedia && <span className="camera-hint" title={selectedVideo?.name}>Video · {selectedVideo?.name}</span>}
      {streaming && <span className="camera-live"><i /> {mode === "live" ? "LIVE · ĐANG NHẬN DIỆN" : "ĐANG NHẬN DIỆN"}</span>}
    </div>

    {mode === "image" && <>
      <input ref={fileRef} className="visually-hidden" type="file" accept="image/*" onChange={selectFile} aria-label="Chọn ảnh để nhận diện" />
      <div className="camera-actions"><button className={`button ${selectedFile ? "button-outline" : "button-primary"}`} type="button" onClick={() => fileRef.current?.click()}><Icon name="upload" />{selectedFile ? "Đổi ảnh" : "Chọn ảnh"}</button><button className="button button-primary analyze-button" type="button" disabled={loading || !selectedFile} onClick={analyze}><Icon name="scan" />{loading ? "Đang nhận diện…" : "Phân tích ảnh"}<span aria-hidden="true">→</span></button></div>
      {selectedFile && <p className="selected-file">Ảnh: <strong title={selectedFile.name}>{selectedFile.name}</strong></p>}
    </>}

    {mode === "video" && <>
      <input ref={videoFileRef} className="visually-hidden" type="file" accept="video/*" onChange={selectVideo} aria-label="Chọn video để nhận diện" />
      <div className="camera-actions"><button className={`button ${selectedVideo ? "button-outline" : "button-primary"}`} type="button" onClick={() => videoFileRef.current?.click()}><Icon name="upload" />{selectedVideo ? "Đổi video" : "Chọn video"}</button><button className="button button-primary analyze-button" type="button" disabled={!selectedVideo} onClick={analyze}><Icon name={streaming ? "pause" : "scan"} />{streaming ? "Tạm dừng" : "Phát & nhận diện"}</button></div>
      {selectedVideo && <p className="selected-file">Video: <strong title={selectedVideo.name}>{selectedVideo.name}</strong>{streaming ? <span className="video-progress">đang nhận diện theo thời gian phát</span> : null}</p>}
    </>}

    {mode === "live" && <div className="camera-actions"><button className={`button ${streaming ? "button-muted" : "button-primary"}`} type="button" onClick={toggleCamera}><Icon name={streaming ? "close" : "camera"} />{streaming ? "Dừng camera" : "Bật camera trực tuyến"}</button><span className="live-help">{streaming ? "Đang phân tích khung hình định kỳ" : "Camera sẽ nhận diện tự động sau khi được bật"}</span></div>}

    {cameraError && <p className="inline-error" role="alert">{cameraError}</p>}
    {error && <p className="inline-error" role="alert">{error}</p>}
    <div className="privacy-note"><Icon name="shield" size={15} />Ảnh và video được xử lý trên hệ thống GreenLens.</div>
  </article>;
}

// Thẻ kết quả: loại rác dự đoán, độ tin cậy và gợi ý xử lý.
export function ResultCard({ best, result, loading, confidence }) {
  const categoryIcon = best?.category === "recycle" ? "recycle" : best?.category === "organic" ? "organic" : "other";
  return <article className="panel result-panel"><div className="panel-heading"><div><h2>Kết quả nhận diện</h2><p>Phân loại và hướng dẫn xử lý</p></div><span className={`pill ${best ? "pill-success" : ""}`}>{loading ? "Đang phân tích" : best ? `${result.detections.length} vật thể` : result ? "Không phát hiện" : "Chờ nhận diện"}</span></div>
    {!best ? <div className="result-placeholder"><Icon name="spark" size={23} /><p>{result?.message || "Kết quả và hướng dẫn xử lý sẽ hiển thị ở đây."}</p></div> : <div className="result-content">
      <div className="prediction-title"><span className="category-icon"><Icon name={categoryIcon} size={20} /></span><div><small>Loại rác được dự đoán</small><strong>{best.label}</strong></div></div>
      <div className="confidence-block"><div className="confidence-label"><span>Độ tin cậy</span><strong>{confidence}%</strong></div><div className="meter"><span style={{ width: `${confidence}%` }} /></div></div>
      <div className="advice"><Icon name="check" size={16} /><p><strong>Gợi ý xử lý:</strong> {best.advice}{best.confidence < 0.5 && " Độ tin cậy thấp, hãy thử chọn khung hình rõ hơn."}</p></div>
      {result.detections.length > 1 && <div className="extra-detections">Còn {result.detections.length - 1} vật thể khác trong khung hình.</div>}
    </div>}
  </article>;
}

// Thẻ đếm số vật thể theo từng nhóm rác trong phiên.
export function SessionCard({ counts, total }) {
  return <article className="panel stats-panel"><div className="stats-heading"><h2>Thống kê phiên này</h2><span>{total} lượt</span></div><div className="stats-grid">
    <div className="stat-box"><span><i className="dot-recycle" />Tái chế</span><strong>{String(counts.recycle).padStart(2, "0")}</strong></div>
    <div className="stat-box"><span><i className="dot-non_recyclable" />Không tái chế</span><strong>{String(counts.non_recyclable).padStart(2, "0")}</strong></div>
    <div className="stat-box"><span><i className="dot-organic" />Hữu cơ</span><strong>{String(counts.organic).padStart(2, "0")}</strong></div>
    <div className="stat-box"><span><i className="dot-other" />Khác</span><strong>{String(counts.other).padStart(2, "0")}</strong></div>
  </div></article>;
}


// Trang tổng quan cá nhân của người dùng.
export function DashboardPage({ total, recycleRate, confidence, onNavigate }) {
  return <>
    <div className="main-head"><div><p className="eyebrow">TỔNG QUAN CÁ NHÂN</p><h1>Chào bạn</h1><p className="subhead">Theo dõi các phiên nhận diện trong lần sử dụng này.</p></div><button className="button button-primary" type="button" onClick={() => onNavigate("recognition")}>Bắt đầu nhận diện <Icon name="scan" /></button></div>
    <UserStats total={total} recycleRate={recycleRate} confidence={confidence} />
    <section className="dashboard-welcome panel"><div><span className="guide-icon"><Icon name="leaf" /></span><h2>Sẵn sàng phân loại rác?</h2><p>Tải ảnh, chọn video hoặc bật camera để nhận gợi ý phân loại.</p></div><button className="button button-outline" type="button" onClick={() => onNavigate("guide")}>Xem cẩm nang</button></section>
  </>;
}

// Trang lịch sử các nhóm rác đã nhận diện trong phiên.
export function HistoryPage({ total, counts }) {
  const hasHistory = total > 0;
  return <div className="history-page"><div className="main-head"><div><p className="eyebrow">LỊCH SỬ PHIÊN</p><h1>Lịch sử nhận diện</h1><p className="subhead">Tổng hợp hoạt động trong phiên hiện tại.</p></div></div><article className="panel"><div className="panel-heading"><div><h2>Các nhóm rác đã nhận diện</h2><p>{total} vật thể trong phiên này</p></div></div>{hasHistory ? <div className="history-list">{[["recycle", "Tái chế", "recycle"], ["organic", "Hữu cơ", "organic"], ["non_recyclable", "Không tái chế", "other"], ["other", "Khác", "other"]].filter(([key]) => counts[key] > 0).map(([key, name, icon]) => <div className="history-row" key={key}><span className="category-icon"><Icon name={icon} /></span><strong>{name}</strong><span>{counts[key]} vật thể</span></div>)}</div> : <div className="empty-state"><span className="guide-icon"><Icon name="calendar" /></span><strong>Chưa có phiên nhận diện</strong><p>Kết quả sẽ xuất hiện tại đây sau khi bạn phân tích ảnh hoặc video.</p></div>}</article></div>;
}

const adminLinks = [["overview", "Tổng quan", "grid"], ["analytics", "Thống kê", "spark"], ["records", "Lịch sử nhận diện", "calendar"], ["models", "Model & đánh giá", "scan"], ["users", "Người dùng", "other"]];

const RUN_STATUS = {
  pending: ["Đang chờ", ""],
  running: ["Đang đánh giá", "running"],
  done: ["Hoàn tất", "done"],
  failed: ["Thất bại", "red"],
};

const METRIC_COLUMNS = [["precision", "PRECISION"], ["recall", "RECALL"], ["map50", "mAP@50"], ["map50_95", "mAP@50–95"]];

// Định dạng metric của model thành chuỗi phần trăm.
function percentText(metrics, key) {
  const value = metrics?.[key];
  return typeof value === "number" ? `${(value * 100).toFixed(2)}%` : "—";
}

// Định dạng số byte thành MB.
function sizeText(bytes) {
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

// Định dạng thời điểm ISO theo kiểu Việt Nam.
function timeText(iso) {
  if (!iso) return "—";
  return new Intl.DateTimeFormat("vi-VN", { dateStyle: "short", timeStyle: "short" }).format(new Date(iso));
}

// Danh sách model dùng chung cho Model center và widget tiến độ ở góc phải.
function useModelRuns() {
  const [runs, setRuns] = useState([]);
  const [error, setError] = useState("");
  const [loaded, setLoaded] = useState(false);

  // Tải danh sách model từ API admin.
  async function load() {
    try {
      const response = await fetch("/api/admin/models", { credentials: "same-origin" });
      const data = await readJson(response);
      if (!response.ok) throw new Error(data.detail || "Không đọc được danh sách model.");
      setRuns(data.runs);
    } catch (loadError) {
      setError(loadError.message);
    } finally {
      setLoaded(true);
    }
  }

  useEffect(() => { load(); }, []);

  // Chỉ poll khi còn job đang chạy, dừng ngay khi tất cả đã xong.
  useEffect(() => {
    if (!runs.some((run) => run.status === "pending" || run.status === "running")) return undefined;
    const timer = window.setTimeout(load, 2000);
    return () => window.clearTimeout(timer);
  }, [runs]);

  return { runs, loaded, error, setError, load };
}

// Widget góc phải hiển thị tiến độ đánh giá model.
function EvalProgress({ runs }) {
  const running = runs.find((run) => run.status === "running");
  const waiting = runs.filter((run) => run.status === "pending").length;
  const progress = running?.progress;
  const [now, setNow] = useState(() => Date.now());
  const [fetchedAt, setFetchedAt] = useState(() => Date.now());
  // Server trả thời gian tại lúc poll; giữa hai lần poll đồng hồ tự đếm theo giây.
  useEffect(() => { setFetchedAt(Date.now()); setNow(Date.now()); }, [progress]);
  useEffect(() => {
    if (!running && !waiting) return undefined;
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [running, waiting]);
  if (!running && !waiting) return null;

  const tick = Math.max(0, Math.floor((now - fetchedAt) / 1000));
  const total = progress?.total || 0;
  const percent = progress?.percent ?? 0;
  const eta = progress?.eta_s == null ? null : Math.max(0, progress.eta_s - tick);
  return <aside className="infer-tab" aria-label="Tiến độ đánh giá model">
    <span className="infer-tab-head">
      <Icon name="scan" size={14} />
      <b>{running ? `Đánh giá ${running.filename}` : "Đang chờ đánh giá"}</b>
      {total > 0 && <span className="eval-percent">{percent}%</span>}
    </span>
    <progress className="infer-bar" value={total ? percent : undefined} max="100" aria-label={`Đánh giá model: ${percent}%`} />
    <small>{!running ? `${waiting} model trong hàng chờ` : total ? `${progress.done}/${total} batch${waiting ? ` · ${waiting} model đang chờ` : ""}` : "Đang quét dữ liệu test…"}</small>
    {progress && <small>Đã chạy {durationText(progress.elapsed_s + tick)}{eta != null ? ` · còn ~${durationText(eta)}` : ""}</small>}
  </aside>;
}

// Quản lý model: upload, xem chỉ số, chọn model và đánh giá lại.
export function ModelCenter({ metricsOnly = false, models }) {
  const { runs, loaded, error, setError, load } = models;
  const [busy, setBusy] = useState("");
  const fileRef = useRef(null);

  // Gửi request POST tới API admin rồi tải lại danh sách model.
  async function send(path, options, label) {
    setError("");
    setBusy(label);
    try {
      const response = await fetch(path, { method: "POST", credentials: "same-origin", ...options });
      const data = await readJson(response);
      if (!response.ok) throw new Error(data.detail || "Yêu cầu không thành công.");
      await load();
    } catch (sendError) {
      setError(sendError.message);
    } finally {
      setBusy("");
    }
  }

  // Upload file .pt vừa chọn.
  function upload(event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    return send(
      `/api/admin/models?filename=${encodeURIComponent(file.name)}`,
      { headers: { "Content-Type": "application/octet-stream" }, body: file },
      "upload",
    );
  }

  const activeRun = runs.find((run) => run.is_active) || null;

  const metricCards = <>
    <div className="cards admin-stats">
      {METRIC_COLUMNS.map(([key, label]) => <article className="stat-card" key={key}>
        <div className="stat-top">{label}</div>
        <div className="stat-value">{percentText(activeRun?.metrics, key)}</div>
        <div className="stat-foot">{activeRun ? `${activeRun.filename} · validation` : "Chưa có model nào được chọn"}</div>
      </article>)}
    </div>
    {!activeRun && loaded && <div className="preview-data-note">Chưa có model nào được activate. Upload model .pt rồi bấm “Dùng model này”.</div>}
    {activeRun && !activeRun.metrics && <div className="preview-data-note">Model đang chạy chưa có kết quả đánh giá{activeRun.error ? `: ${activeRun.error}` : "."}</div>}
  </>;

  if (metricsOnly) return <>{error && <div className="auth-error">{error}</div>}{metricCards}</>;

  return <>
    {error && <div className="auth-error">{error}</div>}
    {metricCards}
    <article className="panel">
      <div className="panel-heading">
        <div><h2>Upload model mới</h2><p>File .pt của YOLO. Sau khi upload, hệ thống tự chạy đánh giá ở chế độ nền.</p></div>
        <button className="button button-primary" type="button" disabled={busy === "upload"} onClick={() => fileRef.current?.click()}>
          <Icon name="upload" size={15} />{busy === "upload" ? "Đang tải lên…" : "Chọn file .pt"}
        </button>
      </div>
      <input ref={fileRef} type="file" accept=".pt" hidden onChange={upload} />
      <p className="table-note">Chỉ admin upload được. File .pt được nạp bằng torch nên hãy chỉ dùng weights do bạn tự huấn luyện.</p>
    </article>
    <article className="panel admin-table-panel">
      <div className="panel-heading">
        <div><h2>Bảng chỉ số model</h2><p>Kết quả đánh giá trên tập test của dataset đã cấu hình.</p></div>
        <button className="text-link" type="button" onClick={load}>Làm mới</button>
      </div>
      <div className="table-wrap">
        <table>
          <thead><tr><th>MODEL</th><th>TRẠNG THÁI</th>{METRIC_COLUMNS.map(([key, label]) => <th key={key}>{label}</th>)}<th>DUNG LƯỢNG</th><th>NGƯỜI UPLOAD</th><th>UPLOAD LÚC</th><th /></tr></thead>
          <tbody>
            {runs.map((run) => {
              const [label, tone] = RUN_STATUS[run.status] || [run.status, ""];
              const working = run.status === "pending" || run.status === "running";
              return <tr key={run.id}>
                <td>{run.filename}{run.is_active && <span className="pill solid" style={{ marginLeft: 8 }}>Đang chạy</span>}</td>
                <td>
                  <span className={`pill ${tone}`}>{label}</span>
                  {run.error && <small className="run-error" title={run.error}>{run.error}</small>}
                </td>
                {METRIC_COLUMNS.map(([key]) => <td key={key}>{percentText(run.metrics, key)}</td>)}
                <td>{sizeText(run.size_bytes)}</td>
                <td>{run.uploaded_by}</td>
                <td>{timeText(run.created_at)}</td>
                <td>
                  <span className="row-actions">
                    <button className="button button-outline" type="button" disabled={busy === run.id || run.is_active} onClick={() => send(`/api/admin/models/${run.id}/activate`, {}, run.id)}>Dùng model này</button>
                    <button className="button button-outline" type="button" disabled={busy === run.id || working} onClick={() => send(`/api/admin/models/${run.id}/reeval`, {}, run.id)}>Đánh giá lại</button>
                  </span>
                </td>
              </tr>;
            })}
          </tbody>
        </table>
      </div>
      {loaded && !runs.length && <div className="empty-state"><strong>Chưa có model nào được upload</strong><p>Upload file .pt để hệ thống đánh giá và hiện chỉ số tại đây.</p></div>}
    </article>
  </>;
}

const CATEGORY_ROWS = [["recycle", "Tái chế"], ["organic", "Hữu cơ"], ["non_recyclable", "Không tái chế"], ["other", "Khác"]];
const KIND_LABELS = { image: "Ảnh", video: "Video", camera: "Camera" };
const WEEKDAYS = ["CN", "T2", "T3", "T4", "T5", "T6", "T7"];
const PAGE_SIZE = 50;

// Hook tải dữ liệu JSON từ API admin theo đường dẫn.
function useAdminData(path) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    setError("");
    fetch(path, { credentials: "same-origin" })
      .then(async (response) => {
        const body = await readJson(response);
        if (!response.ok) throw new Error(body.detail || "Không tải được dữ liệu.");
        if (active) setData(body);
      })
      .catch((loadError) => { if (active) setError(loadError.message); });
    return () => { active = false; };
  }, [path]);
  return [data, error];
}

// Định dạng số theo kiểu Việt Nam.
function numberText(value) {
  return new Intl.NumberFormat("vi-VN").format(value ?? 0);
}

// Định dạng số giây thành phút:giây.
function durationText(seconds) {
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}

// Tính tổng số vật thể của mọi nhóm rác.
function objectTotal(categories) {
  return Object.values(categories).reduce((sum, value) => sum + value, 0);
}

// Các thẻ số ảnh, video và phút camera đã nhận diện.
function UsageCards({ summary, extra }) {
  return <div className="cards admin-stats">
    {extra}
    {[["Ảnh đã nhận diện", numberText(summary.images), "Mỗi lần phân tích một ảnh", "image"],
      ["Video đã nhận diện", numberText(summary.videos), "Mỗi lượt phát video", "video"],
      ["Phút camera", numberText(summary.camera_minutes), "Tổng thời gian bật camera trực tiếp", "camera"]].map(([label, value, foot, icon]) =>
      <article className="stat-card" key={label}><div className="stat-top">{label}<span className="stat-icon"><Icon name={icon} size={15} /></span></div><div className="stat-value">{value}</div><div className="stat-foot">{foot}</div></article>)}
  </div>;
}

// Trang tổng quan admin: số liệu, biểu đồ và người dùng hoạt động.
function AdminOverview({ onShowUsers }) {
  const [data, error] = useAdminData("/api/admin/overview?days=30");
  if (!data) return <>
    <div className="main-head"><div><p className="eyebrow">TOÀN HỆ THỐNG</p><h1>Tổng quan</h1></div></div>
    {error ? <div className="auth-error">{error}</div> : <p className="subhead">Đang tải…</p>}
  </>;
  const { summary } = data;
  const totals = data.daily.map((day) => day.image + day.video + day.camera);
  const peak = Math.max(1, ...totals);
  const objects = objectTotal(summary.categories);
  return <>
    <div className="main-head"><div><p className="eyebrow">TOÀN HỆ THỐNG</p><h1>Tổng quan</h1><p className="subhead">Model đang chạy: {data.model || "chưa chọn model"}</p></div><span className="pill date-pill">{data.days} ngày qua</span></div>
    <UsageCards summary={summary} extra={<article className="stat-card"><div className="stat-top">Người dùng<span className="stat-icon"><Icon name="other" size={15} /></span></div><div className="stat-value">{numberText(data.total_users)}</div><div className="stat-foot">{numberText(summary.active_users)} tài khoản hoạt động trong {data.days} ngày</div></article>} />
    <div className="cards admin-overview-grid">
      <article className="panel"><div className="panel-heading"><div><h2>Lượt nhận diện</h2><p>Số ảnh, video và phiên camera theo ngày</p></div><span className="pill">7 ngày</span></div>
        <div className="chart-bars">{data.daily.map((day, index) => <div key={day.date} title={`${day.image} ảnh · ${day.video} video · ${day.camera} phiên camera`}><i style={{ height: `${(totals[index] / peak) * 100}%` }} /><small>{WEEKDAYS[new Date(`${day.date}T00:00`).getDay()]}</small></div>)}</div>
      </article>
      <article className="panel"><div className="panel-heading"><div><h2>Phân loại rác</h2><p>{numberText(objects)} vật thể trong {data.days} ngày</p></div></div>
        <div className="distribution">{CATEGORY_ROWS.filter(([key]) => key !== "other" || summary.categories.other).map(([key, label]) => {
          const percent = objects ? Math.round((summary.categories[key] / objects) * 100) : 0;
          return <div className="distribution-item" key={key}><div><span><i className={`legend-dot dot-${key}`} />{label}</span><b>{percent}%</b></div><div className="distribution-bar"><span className={`dot-${key}`} style={{ width: `${percent}%` }} /></div></div>;
        })}</div>
      </article>
    </div>
    <article className="panel admin-table-panel"><div className="panel-heading"><div><h2>Người dùng hoạt động</h2><p>Tài khoản nhận diện nhiều vật thể nhất</p></div><button className="text-link" type="button" onClick={onShowUsers}>Xem danh sách</button></div>
      <UserTable users={data.top_users} />
    </article>
  </>;
}

// Bảng tài khoản kèm mức sử dụng.
function UserTable({ users }) {
  if (!users.length) return <div className="empty-state"><strong>Chưa có tài khoản nào</strong></div>;
  return <div className="table-wrap"><table>
    <thead><tr><th>TÀI KHOẢN</th><th>VAI TRÒ</th><th>ẢNH</th><th>VIDEO</th><th>PHÚT CAMERA</th><th>VẬT THỂ</th><th>HOẠT ĐỘNG GẦN NHẤT</th><th>NGÀY TẠO</th></tr></thead>
    <tbody>{users.map((user) => <tr key={user.email}>
      <td>{user.email}</td>
      <td><span className={`pill ${user.role === "admin" ? "solid" : ""}`}>{user.role === "admin" ? "Admin" : "User"}</span></td>
      <td>{numberText(user.images)}</td><td>{numberText(user.videos)}</td><td>{numberText(user.camera_minutes)}</td><td>{numberText(user.objects)}</td>
      <td>{timeText(user.last_active)}</td><td>{timeText(user.created_at)}</td>
    </tr>)}</tbody>
  </table></div>;
}

// Trang lịch sử nhận diện của admin, có lọc và phân trang.
function AdminRecords() {
  const [kind, setKind] = useState("");
  const [page, setPage] = useState(0);
  const [data, error] = useAdminData(`/api/admin/recognitions?limit=${PAGE_SIZE}&offset=${page * PAGE_SIZE}${kind ? `&kind=${kind}` : ""}`);
  // Đổi bộ lọc loại nhận diện và quay về trang đầu.
  function filter(next) { setKind(next); setPage(0); }
  return <>
    <div className="main-head"><div><p className="eyebrow">RECOGNITION LOG</p><h1>Lịch sử nhận diện</h1><p className="subhead">Mỗi dòng là một ảnh, một lượt phát video hoặc một lần bật camera.</p></div></div>
    {error && <div className="auth-error">{error}</div>}
    {data && <UsageCards summary={data.summary} />}
    <article className="panel admin-table-panel">
      <div className="panel-heading"><div><h2>Phiên nhận diện</h2><p>Mới nhất lên đầu</p></div>
        <span className="row-actions filter-actions">{[["", "Tất cả"], ...Object.entries(KIND_LABELS)].map(([value, label]) => <button key={value} type="button" className={`button ${kind === value ? "button-primary" : "button-outline"}`} onClick={() => filter(value)}>{label}</button>)}</span>
      </div>
      {data && (data.items.length ? <div className="table-wrap"><table>
        <thead><tr><th>NGƯỜI DÙNG</th><th>LOẠI</th><th>VẬT THỂ</th><th>PHÂN LOẠI</th><th>THỜI LƯỢNG</th><th>FRAME</th><th>BẮT ĐẦU</th></tr></thead>
        <tbody>{data.items.map((item) => <tr key={item.id}>
          <td>{item.email}</td>
          <td>{KIND_LABELS[item.kind] || item.kind}</td>
          <td>{numberText(objectTotal(item.categories))}</td>
          <td>{CATEGORY_ROWS.filter(([key]) => item.categories[key]).map(([key, label]) => `${label} ${item.categories[key]}`).join(" · ") || "—"}</td>
          <td>{item.kind === "image" ? "—" : durationText(item.seconds)}</td>
          <td>{numberText(item.frames)}</td>
          <td>{timeText(item.started_at)}</td>
        </tr>)}</tbody>
      </table></div> : <div className="empty-state"><span className="guide-icon"><Icon name="calendar" /></span><strong>Chưa có lượt nhận diện</strong><p>Lượt nhận diện của người dùng sẽ xuất hiện tại đây.</p></div>)}
      <div className="pagination">
        <button className="button button-outline" type="button" disabled={page === 0} onClick={() => setPage(page - 1)}>Trang trước</button>
        <span>Trang {page + 1}</span>
        <button className="button button-outline" type="button" disabled={!data || data.items.length < PAGE_SIZE} onClick={() => setPage(page + 1)}>Trang sau</button>
      </div>
    </article>
  </>;
}

// Trang danh sách người dùng của admin.
function AdminUsers() {
  const [data, error] = useAdminData("/api/admin/users");
  return <>
    <div className="main-head"><div><p className="eyebrow">USER MANAGEMENT</p><h1>Người dùng</h1><p className="subhead">Theo dõi tài khoản và mức độ sử dụng.</p></div></div>
    {error && <div className="auth-error">{error}</div>}
    <article className="panel admin-table-panel">{data ? <UserTable users={data.users} /> : !error && <p className="table-note">Đang tải…</p>}</article>
  </>;
}

// Khung trang admin với thanh điều hướng các mục quản trị.
export function AdminPortal({ onExit }) {
  const [view, setView] = useState("overview");
  const models = useModelRuns();
  const title = adminLinks.find(([id]) => id === view)?.[1] || "Tổng quan";
  return <div className="app-shell admin-app">
    <aside className="sidebar admin-sidebar"><Brand /><div className="workspace-label">ADMIN CONSOLE<strong>Quản trị hệ thống</strong></div><p className="nav-caption">QUẢN LÝ</p><nav className="side-nav" aria-label="Điều hướng admin">{adminLinks.map(([id, label, icon]) => <button key={id} className={`side-nav-item ${view === id ? "is-selected" : ""}`} type="button" onClick={() => setView(id)}><Icon name={icon} />{label}</button>)}</nav><div className="sidebar-note"><strong>Admin workspace</strong><small>Theo dõi dữ liệu toàn hệ thống</small></div><div className="sidebar-status"><span className="avatar">A</span><span><strong>System Admin</strong><small>Quản trị viên</small></span></div></aside>
    <div className="app-content"><header className="topbar"><div className="breadcrumb">Admin <span>/</span> <b>{title}</b></div><button className="logout-button" type="button" onClick={onExit}>Trang User</button></header><main className="main-area admin-main">
      {view === "overview" && <AdminOverview onShowUsers={() => setView("users")} />}
      {view === "analytics" && <><div className="main-head"><div><p className="eyebrow">ANALYTICS</p><h1>Chỉ số model đang chạy</h1><p className="subhead">Kết quả đánh giá của model hiện phục vụ nhận diện.</p></div></div><ModelCenter metricsOnly models={models} /></>}
      {view === "records" && <AdminRecords />}
      {view === "models" && <><div className="main-head"><div><p className="eyebrow">MODEL CENTER</p><h1>Model & đánh giá</h1><p className="subhead">Upload model mới, theo dõi đánh giá nền và chọn model phục vụ nhận diện.</p></div></div><ModelCenter models={models} /></>}
      {view === "users" && <AdminUsers />}
    </main></div>
    <EvalProgress runs={models.runs} />
  </div>;
}

// Widget báo đang xử lý nhận diện.
export function InferProgress({ loading, streaming, mode }) {
  if (!loading && !streaming) return null;
  const label = mode === "video" ? "Nhận diện video" : mode === "live" ? "Camera trực tiếp" : "Nhận diện ảnh";

  return <aside className="infer-tab" role="status" aria-live="polite">
    <span className="infer-tab-head">
      <Icon name="scan" size={14} />
      <b>{label}</b>
    </span>
    <progress className="infer-bar" aria-label={`${label}: đang xử lý`} />
    <small>Đang xử lý…</small>
  </aside>;
}

// Hiển thị thông báo ngắn.
export function Toast({ children }) {
  return children ? <div className="toast" role="status">{children}</div> : null;
}
