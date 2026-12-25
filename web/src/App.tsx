import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Link, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { NewOfferPage } from "./pages/NewOfferPage";
import { OfferDetailPage } from "./pages/OfferDetailPage";
import { OffersPage } from "./pages/OffersPage";
import { ProfilePage } from "./pages/ProfilePage";
import { RemindersPage } from "./pages/RemindersPage";
import { StatsPage } from "./pages/StatsPage";

// La API está en la propia máquina: "always" evita que el navegador "sin wifi" deje todo en Cargando….
const queryClient = new QueryClient({
  defaultOptions: {
    queries: { retry: 1, refetchOnWindowFocus: false, networkMode: "always" },
    mutations: { networkMode: "always" },
  },
});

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
            <Route path="ofertas/:id" element={<OfferDetailPage />} />
            <Route path="perfil" element={<ProfilePage />} />
            <Route
              path="recordatorios"
              element={<RemindersPage />}
            />
            <Route
              path="estadisticas"
              element={<StatsPage />}
            />
            <Route path="*" element={<NotFound />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  );
}
