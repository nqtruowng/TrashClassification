import { useEffect, useRef, useState } from "react";
import {
  AdminPortal,
  AppHeader,
  DashboardPage,
  HistoryPage,
  AuthPage,
  GuidePage,
  InferProgress,
  PageHeading,
  displayPercent,
  readJson,
  RecognitionPanel,
  ResultCard,
  SessionCard,
  Sidebar,
  Toast,
  USER_PAGES,
  UserStats,
} from "./components.jsx";

const PAGE_IDS = USER_PAGES.map(([id]) => id);
// Đọc trang hiện tại từ hash URL, trả null nếu không hợp lệ.
const pageFromHash = () => {
  const hash = window.location.hash.slice(1);
  return PAGE_IDS.includes(hash) ? hash : null;
};

// crypto.randomUUID chỉ có trên HTTPS/localhost; getRandomValues chạy được cả qua http LAN.
// Sinh UUID v4 ngẫu nhiên làm mã phiên video/camera.
const newSessionId = () => "10000000-1000-4000-8000-100000000000".replace(/[018]/g, (c) => (c ^ (crypto.getRandomValues(new Uint8Array(1))[0] & (15 >> (c / 4)))).toString(16));

// Component gốc: quản lý đăng nhập, điều hướng và luồng nhận diện ảnh/video/camera.
function App() {
  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const liveTimerRef = useRef(null);
  const fileRef = useRef(null);
  const videoFileRef = useRef(null);
  const seenTracksRef = useRef(new Set());
  // Mỗi lượt phát video / lần bật camera là một phiên để admin đếm video và phút camera.
  const sessionRef = useRef(newSessionId());
  const [mode, setMode] = useState("image");
  const [streaming, setStreaming] = useState(false);
  const [selectedFile, setSelectedFile] = useState(null);
  const [selectedVideo, setSelectedVideo] = useState(null);
  const [previewUrl, setPreviewUrl] = useState("");
  const [videoUrl, setVideoUrl] = useState("");
  const [resultImageUrl, setResultImageUrl] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const [counts, setCounts] = useState({ recycle: 0, non_recyclable: 0, organic: 0, other: 0 });
  const [toast, setToast] = useState("");
  const [cameraError, setCameraError] = useState("");
  const [page, setPage] = useState(() => pageFromHash() || "dashboard");
  const [adminPortal, setAdminPortal] = useState(false);
  const [authUser, setAuthUser] = useState(null);
  const [authLoading, setAuthLoading] = useState(true);

  useEffect(() => {
    let active = true;
    fetch("/api/auth/me", { credentials: "same-origin" })
      .then((response) => response.ok ? response.json() : null)
      .then((data) => { if (active) setAuthUser(data?.user || null); })
      .catch(() => { if (active) setAuthUser(null); })
      .finally(() => { if (active) setAuthLoading(false); });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    // Đồng bộ trang đang hiển thị khi hash URL thay đổi.
    const syncPage = () => { const next = pageFromHash(); if (next) setPage(next); };
    window.addEventListener("hashchange", syncPage);
    window.addEventListener("popstate", syncPage);
    return () => {
      window.removeEventListener("hashchange", syncPage);
      window.removeEventListener("popstate", syncPage);
    };
  }, []);

  // Chuyển trang, cập nhật hash URL và cuộn lên đầu.
  function navigate(event, nextPage) {
    event?.preventDefault();
    const hash = `#${nextPage}`;
    if (window.location.hash !== hash) window.history.pushState({}, "", hash);
    setPage(nextPage);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  // Gọi API đăng xuất và xóa người dùng khỏi state.
  async function logout() {
    try { await fetch("/api/auth/logout", { method: "POST", credentials: "same-origin" }); }
    finally { setAuthUser(null); }
  }

  useEffect(() => () => {
    if (liveTimerRef.current) window.clearTimeout(liveTimerRef.current);
    streamRef.current?.getTracks().forEach((track) => track.stop());
  }, []);
  useEffect(() => () => { if (previewUrl) URL.revokeObjectURL(previewUrl); }, [previewUrl]);
  useEffect(() => () => { if (videoUrl) URL.revokeObjectURL(videoUrl); }, [videoUrl]);
  useEffect(() => () => { if (resultImageUrl) URL.revokeObjectURL(resultImageUrl); }, [resultImageUrl]);
  useEffect(() => {
    if (!toast) return undefined;
    const timer = window.setTimeout(() => setToast(""), 2800);
    return () => window.clearTimeout(timer);
  }, [toast]);
  useEffect(() => {
    if (videoRef.current && streamRef.current) videoRef.current.srcObject = streamRef.current;
  }, [streaming, mode]);

  // Gửi ảnh lên backend và trả kết quả nhận diện.
  async function requestPrediction(image, endpoint = "/api/predict/image") {
    const response = await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/octet-stream" },
      body: image,
    });
    const data = await readJson(response);
    if (!response.ok) throw new Error(data.error || "Không thể chạy nhận diện.");
    return data;
  }

  // Cộng các vật thể vừa nhận diện vào thống kê phiên.
  function recordDetections(detections) {
    if (!detections.length) return;
    setCounts((current) => {
      const next = { ...current };
      for (const detection of detections) next[detection.category] = (next[detection.category] || 0) + 1;
      return next;
    });
  }

  // Chụp frame hiện tại của video, thu nhỏ và nén thành JPEG.
  async function captureFrame(video) {
    if (!video || video.readyState < 2 || !video.videoWidth || !video.videoHeight) return null;
    // Thu nhỏ về cạnh dài 1088px (đúng imgsz của model): frame nhẹ hơn nên bbox ít trễ hơn.
    // Box trả về theo toạ độ frame đã thu nhỏ, overlay scale theo image_size nên vẫn khớp.
    const scale = Math.min(1, 1088 / Math.max(video.videoWidth, video.videoHeight));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(video.videoWidth * scale);
    canvas.height = Math.round(video.videoHeight * scale);
    canvas.getContext("2d").drawImage(video, 0, 0, canvas.width, canvas.height);
    return new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.85));
  }

  // Khung hình camera và video đang phát: chỉ cập nhật bbox, không thay ảnh hiển thị.
  async function detectFrame(video, endpoint) {
    const frame = await captureFrame(video);
    if (!frame) return;
    try {
      const data = await requestPrediction(frame, endpoint);
      setResult(data);
      // Video: mọi box đều được vẽ, nhưng chỉ đếm box có track_id và mỗi track_id một lần.
      if (data.found) {
        const tracked = endpoint.includes("/video/");
        const fresh = data.detections.filter((detection) => !tracked || (detection.track_id != null && !seenTracksRef.current.has(detection.track_id)));
        for (const detection of fresh) if (detection.track_id != null) seenTracksRef.current.add(detection.track_id);
        recordDetections(fresh);
      }
      setError("");
    } catch (requestError) {
      setError(requestError.message || "Không kết nối được model. Hãy kiểm tra backend Docker.");
    }
  }

  // Nhận diện ảnh đã chọn, hiển thị kết quả và cập nhật thống kê.
  async function analyzeImage(image) {
    setError("");
    setLoading(true);
    try {
      const data = await requestPrediction(image);
      setResult(data);
      setResultImageUrl(URL.createObjectURL(image));
      if (data.found) {
        recordDetections(data.detections);
        setToast(`Model phát hiện ${data.detections.length} vật thể.`);
      } else {
        setToast("Model chưa phát hiện vật thể.");
      }
      return data;
    } catch (requestError) {
      setError(requestError.message || "Không kết nối được model. Hãy kiểm tra backend Docker.");
      return null;
    } finally {
      setLoading(false);
    }
  }

  // Tắt camera và dừng vòng lặp nhận diện.
  function stopCamera() {
    if (liveTimerRef.current) window.clearTimeout(liveTimerRef.current);
    liveTimerRef.current = null;
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    setStreaming(false);
  }

  // Bật/tắt camera và nhận diện định kỳ khi camera đang bật.
  async function toggleCamera() {
    if (streamRef.current) {
      stopCamera();
      return;
    }
    if (!navigator.mediaDevices?.getUserMedia) {
      setCameraError("Trình duyệt này không hỗ trợ camera. Hãy mở ứng dụng qua HTTPS hoặc localhost.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" }, audio: false });
      streamRef.current = stream;
      sessionRef.current = newSessionId();
      setResult(null);
      setResultImageUrl("");
      setError("");
      setCameraError("");
      setStreaming(true);

      // Nhận diện frame camera kế tiếp rồi hẹn lượt sau.
      const recognizeNextFrame = async () => {
        if (streamRef.current !== stream) return;
        await detectFrame(videoRef.current, `/api/predict/camera/frame?session=${sessionRef.current}`);
        if (streamRef.current === stream) liveTimerRef.current = window.setTimeout(recognizeNextFrame, 2200);
      };
      liveTimerRef.current = window.setTimeout(recognizeNextFrame, 900);
    } catch {
      setCameraError("Không mở được camera. Hãy cấp quyền truy cập camera trên trình duyệt.");
    }
  }

  // Nhận ảnh người dùng chọn và hiển thị bản xem trước.
  function selectFile(event) {
    const file = event.target.files?.[0];
    if (!file) return;
    if (streamRef.current) stopCamera();
    setSelectedFile(file);
    setPreviewUrl(URL.createObjectURL(file));
    setResult(null);
    setResultImageUrl("");
    setCameraError("");
    setError("");
    event.target.value = "";
  }

  // Nhận video người dùng chọn và mở phiên nhận diện mới.
  function selectVideo(event) {
    const file = event.target.files?.[0];
    if (!file) return;
    if (streamRef.current) stopCamera();
    stopVideoDetection();
    seenTracksRef.current.clear();
    sessionRef.current = newSessionId();
    setSelectedVideo(file);
    setVideoUrl(URL.createObjectURL(file));
    setResult(null);
    setResultImageUrl("");
    setError("");
    event.target.value = "";
  }

  // Đổi chế độ nhận diện, dừng camera/video và xóa kết quả cũ.
  function changeMode(nextMode) {
    if (nextMode === mode) return;
    if (streamRef.current && nextMode !== "live") stopCamera();
    if (mode === "video") stopVideoDetection();
    setMode(nextMode);
    setResult(null);
    setResultImageUrl("");
    setError("");
    setCameraError("");
  }

  // ponytail: nhận diện tuần tự theo tốc độ model (không bám framerate video);
  // giảm 150ms hoặc chuyển sang WebSocket nếu cần bbox mượt hơn.
  // Bắt đầu nhận diện liên tục các frame khi video đang phát.
  function startVideoDetection() {
    if (liveTimerRef.current) return;
    if (videoRef.current?.currentTime === 0) {
      seenTracksRef.current.clear();
      sessionRef.current = newSessionId();
    }
    // Nhận diện frame video hiện tại rồi hẹn lượt sau nếu video còn phát.
    const tick = async () => {
      const video = videoRef.current;
      if (!video || video.paused || video.ended) { stopVideoDetection(); return; }
      await detectFrame(video, `/api/predict/video/frame?session=${sessionRef.current}`);
      if (liveTimerRef.current === null) return;
      const current = videoRef.current;
      if (current && !current.paused && !current.ended) liveTimerRef.current = window.setTimeout(tick, 150);
      else stopVideoDetection();
    };
    setStreaming(true);
    liveTimerRef.current = window.setTimeout(tick, 0);
  }

  // Dừng vòng lặp nhận diện video.
  function stopVideoDetection() {
    if (liveTimerRef.current) window.clearTimeout(liveTimerRef.current);
    liveTimerRef.current = null;
    setStreaming(false);
  }

  // Xử lý nút chính: phân tích ảnh hoặc phát/tạm dừng video.
  function analyze() {
    if (mode === "image") return selectedFile ? analyzeImage(selectedFile) : undefined;
    if (mode === "video") {
      const video = videoRef.current;
      if (video?.paused || video?.ended) video.play().catch(() => setError("Không phát được video này."));
      else video?.pause();
    }
    return undefined;
  }

  const best = result?.found ? result.detections[0] : null;
  const total = Object.values(counts).reduce((sum, count) => sum + count, 0);
  const confidence = best ? displayPercent(best.confidence) : 0;
  const recycleRate = total ? Math.round((counts.recycle / total) * 100) : 0;
  const today = new Intl.DateTimeFormat("vi-VN", { weekday: "long", day: "numeric", month: "long" }).format(new Date());

  if (authLoading) return <div className="auth-loading" role="status">Đang kiểm tra phiên đăng nhập…</div>;
  if (!authUser) return <AuthPage onAuthenticated={setAuthUser} />;
  if (adminPortal && authUser.role === "admin") return <AdminPortal onExit={() => setAdminPortal(false)} />;

  return <div className="app-shell">
    <Sidebar page={page} onNavigate={navigate} />
    <div className="app-content">
      <AppHeader page={page} user={authUser} onLogout={logout} onAdmin={() => setAdminPortal(true)} />
      <main className="main-area">
        {page === "guide" ? <GuidePage onNavigate={navigate} /> : page === "dashboard" ? <DashboardPage total={total} recycleRate={recycleRate} confidence={confidence} onNavigate={(next) => navigate(null, next)} /> : page === "history" ? <HistoryPage total={total} counts={counts} /> : <>
          <PageHeading today={today} />
          <UserStats total={total} recycleRate={recycleRate} confidence={confidence} />
          <section className="cards user-grid">
            <RecognitionPanel mode={mode} onModeChange={changeMode} videoRef={videoRef} fileRef={fileRef} videoFileRef={videoFileRef} streaming={streaming} previewUrl={previewUrl} videoUrl={videoUrl} resultImageUrl={resultImageUrl} result={result} selectedFile={selectedFile} selectedVideo={selectedVideo} loading={loading} onVideoPlay={startVideoDetection} onVideoPause={stopVideoDetection} onVideoSeek={() => setResult(null)} error={error} cameraError={cameraError} toggleCamera={toggleCamera} selectFile={selectFile} selectVideo={selectVideo} analyze={analyze} />
            <div className="right-stack"><ResultCard best={best} result={result} loading={loading} confidence={confidence} /><SessionCard counts={counts} total={total} /></div>
          </section>
        </>}
      </main>
    </div>
    <InferProgress loading={loading} streaming={streaming} mode={mode} />
    <Toast>{toast}</Toast>
  </div>;
}

export default App;
