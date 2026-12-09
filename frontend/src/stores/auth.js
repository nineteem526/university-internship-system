import { computed, ref } from "vue";
import { defineStore } from "pinia";
import http from "../api/http";

export const useAuthStore = defineStore("auth", () => {
  const token = ref(localStorage.getItem("internship_token") || "");
  const savedUser = localStorage.getItem("internship_user");
  const user = ref(savedUser ? JSON.parse(savedUser) : null);

  const isAuthenticated = computed(() => Boolean(token.value && user.value));
  const isAdmin = computed(() => user.value?.role === "admin");
  const isTeacher = computed(() => user.value?.role === "teacher");
  const isStudent = computed(() => user.value?.role === "student");

  async function login(username, password) {
    const data = await http.post("/auth/login", { username, password });
    token.value = data.access_token;
    user.value = data.user;
    localStorage.setItem("internship_token", data.access_token);
    localStorage.setItem("internship_user", JSON.stringify(data.user));
    return data.user;
  }

  async function fetchMe() {
    if (!token.value) return null;
    const data = await http.get("/auth/me");
    user.value = data;
    localStorage.setItem("internship_user", JSON.stringify(data));
    return data;
  }

  function logout() {
    token.value = "";
    user.value = null;
    localStorage.removeItem("internship_token");
    localStorage.removeItem("internship_user");
  }

  return {
    token,
    user,
    isAuthenticated,
    isAdmin,
    isTeacher,
    isStudent,
    login,
    fetchMe,
    logout,
  };
});
