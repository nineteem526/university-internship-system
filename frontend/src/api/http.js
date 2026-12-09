import axios from "axios";
import { ElMessage } from "element-plus";

const http = axios.create({
  baseURL: "/api",
  timeout: 30000,
});

http.interceptors.request.use((config) => {
  const token = localStorage.getItem("internship_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

http.interceptors.response.use(
  (response) => response.data,
  (error) => {
    const status = error?.response?.status;
    const detail = error?.response?.data?.detail;
    if (status === 401) {
      localStorage.removeItem("internship_token");
      localStorage.removeItem("internship_user");
      if (!window.location.pathname.startsWith("/login")) {
        window.location.href = `/login?redirect=${encodeURIComponent(window.location.pathname + window.location.search)}`;
      }
    }
    ElMessage.error(detail || error?.message || "请求失败，请稍后重试");
    return Promise.reject(error);
  }
);

export async function downloadFile(apiPath, fallbackFilename = "download") {
  const token = localStorage.getItem("internship_token");
  const resp = await axios.get(`/api${apiPath}`, {
    responseType: "blob",
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });

  let filename = fallbackFilename;
  const disp = resp.headers["content-disposition"] || "";
  const utf8Match = disp.match(/filename\*=UTF-8''([^;]+)/i);
  if (utf8Match && utf8Match[1]) {
    try {
      filename = decodeURIComponent(utf8Match[1]);
    } catch {
      filename = fallbackFilename;
    }
  } else {
    const basicMatch = disp.match(/filename="?([^"]+)"?/i);
    if (basicMatch && basicMatch[1]) {
      filename = basicMatch[1];
    }
  }

  const blob = new Blob([resp.data]);
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  window.URL.revokeObjectURL(url);
}

export default http;
