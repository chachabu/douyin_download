const shareText = document.querySelector("#shareText");
const parseButton = document.querySelector("#parseButton");
const clearButton = document.querySelector("#clearButton");
const resultPanel = document.querySelector("#resultPanel");
const emptyPanel = document.querySelector("#emptyPanel");
const serviceStatus = document.querySelector("#serviceStatus");
const message = document.querySelector("#message");
const videoTitle = document.querySelector("#videoTitle");
const videoAuthor = document.querySelector("#videoAuthor");
const coverImage = document.querySelector("#coverImage");
const sourceUrl = document.querySelector("#sourceUrl");
const copyTitleButton = document.querySelector("#copyTitleButton");
const downloadButton = document.querySelector("#downloadButton");

let currentResult = null;

function setMessage(text, type = "") {
  message.textContent = text || "";
  message.className = `message ${type}`.trim();
}

function setLoading(isLoading) {
  parseButton.disabled = isLoading;
  parseButton.textContent = isLoading ? "解析中" : "解析视频";
}

function getErrorMessage(errorPayload) {
  if (errorPayload && errorPayload.detail && errorPayload.detail.message) {
    return errorPayload.detail.message;
  }
  return "请求失败，请稍后重试。";
}

async function checkHealth() {
  try {
    const response = await fetch("/api/health");
    const data = await response.json();
    if (data.local_parser_available || data.browser_fallback_available) {
      serviceStatus.textContent = "服务正常";
      serviceStatus.className = "service-status ready";
    } else if (data.fallback_parser_configured) {
      serviceStatus.textContent = "接口模式";
      serviceStatus.className = "service-status warning";
    } else {
      serviceStatus.textContent = "缺少 yt-dlp";
      serviceStatus.className = "service-status warning";
    }
  } catch (error) {
    serviceStatus.textContent = "服务异常";
    serviceStatus.className = "service-status warning";
  }
}

function showResult(result) {
  currentResult = result;
  videoTitle.textContent = result.title || "未命名视频";
  sourceUrl.href = result.source_url;
  sourceUrl.textContent = result.source_url;

  if (result.author) {
    videoAuthor.hidden = false;
    videoAuthor.textContent = result.author;
  } else {
    videoAuthor.hidden = true;
    videoAuthor.textContent = "";
  }

  if (result.cover_url) {
    coverImage.hidden = false;
    coverImage.src = result.cover_url;
  } else {
    coverImage.hidden = true;
    coverImage.removeAttribute("src");
  }

  emptyPanel.hidden = true;
  resultPanel.hidden = false;
}

async function parseVideo() {
  const text = shareText.value.trim();
  if (!text) {
    setMessage("请先粘贴抖音分享文本或链接。", "error");
    shareText.focus();
    return;
  }

  setLoading(true);
  setMessage("正在解析视频...");
  try {
    const response = await fetch("/api/parse", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({text})
    });
    const data = await response.json();
    if (!response.ok) {
      throw data;
    }
    showResult(data);
    setMessage("解析完成。", "success");
  } catch (error) {
    setMessage(getErrorMessage(error), "error");
  } finally {
    setLoading(false);
  }
}

async function copyTitle() {
  if (!currentResult || !currentResult.title) {
    setMessage("当前没有可复制的标题。", "error");
    return;
  }
  try {
    await navigator.clipboard.writeText(currentResult.title);
    setMessage("标题已复制。", "success");
  } catch (error) {
    setMessage("复制失败，请手动选中标题复制。", "error");
  }
}

function downloadVideo() {
  if (!currentResult || !currentResult.video_url) {
    setMessage("当前没有可下载的视频地址。", "error");
    return;
  }
  const params = new URLSearchParams({
    url: currentResult.video_url,
    source_url: currentResult.source_url,
    title: currentResult.title || "douyin-video"
  });
  window.location.href = `/api/download?${params.toString()}`;
}

function clearAll() {
  shareText.value = "";
  currentResult = null;
  resultPanel.hidden = true;
  emptyPanel.hidden = false;
  coverImage.hidden = true;
  coverImage.removeAttribute("src");
  setMessage("");
  shareText.focus();
}

parseButton.addEventListener("click", parseVideo);
clearButton.addEventListener("click", clearAll);
copyTitleButton.addEventListener("click", copyTitle);
downloadButton.addEventListener("click", downloadVideo);

shareText.addEventListener("keydown", (event) => {
  if ((event.metaKey || event.ctrlKey) && event.key === "Enter") {
    parseVideo();
  }
});

checkHealth();
