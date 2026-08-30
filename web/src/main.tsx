import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App";
import "./styles/index.css";
import "highlight.js/styles/github.css";
import { useThemeStore } from "./store/themeStore";
import { useAuthStore } from "./store/authStore";

useThemeStore.getState().init();
useAuthStore.getState().restore();

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </React.StrictMode>
);
