const CONFIG = {
  API_BASE:
    window.location.hostname === "127.0.0.1" || window.location.hostname === "localhost"
      ? "http://127.0.0.1:8080"
      : "https://campusassist-backend-876387548994.asia-south1.run.app"
};

export default CONFIG;
