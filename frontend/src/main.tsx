import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import App from "./App";
import SearchPage from "./pages/SearchPage";
import GrantPage from "./pages/GrantPage";
import CustomPage from "./pages/CustomPage";
import SourcesPage from "./pages/SourcesPage";
import BookmarksPage from "./pages/BookmarksPage";
import "./index.css";

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <BrowserRouter>
      <Routes>
        <Route element={<App />}>
          <Route index element={<SearchPage />} />
          <Route path="grants/:id" element={<GrantPage />} />
          <Route path="custom" element={<CustomPage />} />
          <Route path="bookmarks" element={<BookmarksPage />} />
          <Route path="sources" element={<SourcesPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  </React.StrictMode>
);
