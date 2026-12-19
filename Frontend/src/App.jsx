import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import Footer from './components/Footer';
import Navbar from './components/Navbar';
import { ToastProvider } from './components/ToastContext';
import ExplorePage from './pages/ExplorePage';
import HomePage from './pages/HomePage';
import LibraryPage from './pages/LibraryPage';
import ProcessingPage from './pages/ProcessingPage';
import RecipePage from './pages/RecipePage';
import UploadPage from './pages/UploadPage';

export default function App() {
  return (
    <ToastProvider>
      <BrowserRouter>
        <div className="flex min-h-screen flex-col bg-[#FAF5EC] text-[#2C1B12]">
          <Navbar />
          <main className="flex-1">
            <Routes>
              <Route path="/" element={<HomePage />} />
              <Route path="/explore" element={<ExplorePage />} />
              <Route path="/upload" element={<UploadPage />} />
              <Route path="/processing/:jobId" element={<ProcessingPage />} />
              <Route path="/recipes/:recipeId" element={<RecipePage />} />
              <Route path="/library" element={<LibraryPage />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </main>
          <Footer />
        </div>
      </BrowserRouter>
    </ToastProvider>
  );
}
