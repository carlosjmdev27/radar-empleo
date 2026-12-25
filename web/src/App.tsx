import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Link, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { NewOfferPage } from "./pages/NewOfferPage";
import { OffersPage } from "./pages/OffersPage";
import { ProfilePage } from "./pages/ProfilePage";

// La API está en la propia máquina: "always" evita que el navegador "sin wifi" deje todo en Cargando….
const queryClient = new QueryClient({
  defaultOptions: {
    queries: { retry: 1, refetchOnWindowFocus: false, networkMode: "always" },
    mutations: { networkMode: "always" },
  },
});

/** Las pantallas llegan en las tareas 2-6 del sprint 3; mientras, cada ruta dice qué mostrará. */
function Section({ title, text }: { title: string; text: string }) {
  return (
    <section>
      <h2 className="mb-2 text-xl font-semibold">{title}</h2>
      <p className="text-slate-600">{text}</p>
    </section>
  );
}

function NotFound() {
  return (
    <section>
      <h2 className="mb-2 text-xl font-semibold">Página no encontrada</h2>
      <Link to="/" className="text-blue-700 underline">
        Volver a las ofertas
      </Link>
    </section>
  );
}

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route element={<Layout />}>
            <Route index element={<OffersPage />} />
            <Route path="ofertas/nueva" element={<NewOfferPage />} />
            <Route
              path="ofertas/:id"
              element={<Section title="Detalle de la oferta" text="Aquí verás el encaje, los requisitos y tu candidatura." />}
            />
            <Route path="perfil" element={<ProfilePage />} />
            <Route
              path="recordatorios"
              element={<Section title="Recordatorios" text="Aquí verás tus recordatorios pendientes." />}
            />
            <Route
              path="estadisticas"
              element={<Section title="Estadísticas" text="Aquí verás qué requisitos te faltan más." />}
            />
            <Route path="*" element={<NotFound />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  );
}
