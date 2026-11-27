import { Route, Routes } from "react-router";
import { AuthProvider } from "./lib/auth";
import SiteLayout from "./layouts/SiteLayout";
import AppLayout from "./layouts/AppLayout";
import Home from "./pages/Home";
import Features from "./pages/Features";
import HowItWorks from "./pages/HowItWorks";
import Pricing from "./pages/Pricing";
import FAQ from "./pages/FAQ";
import Contact from "./pages/Contact";
import Signup from "./pages/Signup";
import Login from "./pages/Login";
import ForgotPassword from "./pages/ForgotPassword";
import NotFound from "./pages/NotFound";
import Dashboard from "./pages/app/Dashboard";
import UploadDocument from "./pages/app/UploadDocument";
import Transactions from "./pages/app/Transactions";
import Invoices from "./pages/app/Invoices";
import TaxEstimate from "./pages/app/TaxEstimate";
import Export from "./pages/app/Export";

export default function App() {
  return (
    <AuthProvider>
      <Routes>
        <Route element={<SiteLayout />}>
          <Route index element={<Home />} />
          <Route path="features" element={<Features />} />
          <Route path="how-it-works" element={<HowItWorks />} />
          <Route path="pricing" element={<Pricing />} />
          <Route path="faq" element={<FAQ />} />
          <Route path="contact" element={<Contact />} />
          <Route path="signup" element={<Signup />} />
          <Route path="login" element={<Login />} />
          <Route path="forgot-password" element={<ForgotPassword />} />
          <Route path="*" element={<NotFound />} />
        </Route>
        <Route element={<AppLayout />}>
          <Route path="dashboard" element={<Dashboard />} />
          <Route path="upload" element={<UploadDocument />} />
          <Route path="transactions" element={<Transactions />} />
          <Route path="invoices" element={<Invoices />} />
          <Route path="tax-estimate" element={<TaxEstimate />} />
          <Route path="export" element={<Export />} />
        </Route>
      </Routes>
    </AuthProvider>
  );
}
