import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import "./styles.css";
import "./styles/glass.css";
import Inicio from "./pages/Inicio";
import Landing from "./pages/Landing";
import { Nosotros, Blog, Articulo, Faq, Descargar } from "./pages/PublicPages";
import { SiteScroll } from "./components/SiteChrome";
import Proyecto from "./pages/Proyecto";
import Documentacion from "./pages/Documentacion";
import EjemploUI from "./pages/EjemploUI";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <SiteScroll/>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/inicio" element={<Inicio />} />
        <Route path="/nosotros" element={<Nosotros />} />
        <Route path="/descargar" element={<Descargar />} />
        {/* Precios retirado: es un producto, no se vende por ahora */}
        <Route path="/precio" element={<Navigate to="/inicio" replace />} />
        <Route path="/precios" element={<Navigate to="/inicio" replace />} />
        <Route path="/blog" element={<Blog />} />
        <Route path="/blog/:slug" element={<Articulo />} />
        <Route path="/faq" element={<Faq />} />
        <Route path="/documentacion" element={<Documentacion />} />
        <Route path="/proyecto/:id" element={<Proyecto />} />
        <Route path="/ejemplo" element={<EjemploUI />} />
        <Route path="*" element={<Navigate to="/inicio" replace />} />
      </Routes>
    </BrowserRouter>
  </StrictMode>,
);
