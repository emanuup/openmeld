import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import "./styles.css";
import "./styles/glass.css";
import Inicio from "./pages/Inicio";
import Landing from "./pages/Landing";
import { Nosotros, Precio, Blog, Articulo, Faq } from "./pages/PublicPages";
import { SiteScroll } from "./components/SiteChrome";
import Proyecto from "./pages/Proyecto";
import EjemploUI from "./pages/EjemploUI";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <SiteScroll/>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/inicio" element={<Inicio />} />
        <Route path="/nosotros" element={<Nosotros />} />
        <Route path="/precio" element={<Precio />} />
        <Route path="/blog" element={<Blog />} />
        <Route path="/blog/:slug" element={<Articulo />} />
        <Route path="/faq" element={<Faq />} />
        <Route path="/proyecto/:id" element={<Proyecto />} />
        <Route path="/ejemplo" element={<EjemploUI />} />
      </Routes>
    </BrowserRouter>
  </StrictMode>,
);
