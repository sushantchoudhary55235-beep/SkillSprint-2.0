import { Navbar } from '../components/Navbar';
import { Hero } from '../components/Hero';
import { Features } from '../components/Features';
import { Workflow } from '../components/Workflow';
import { RoleCards } from '../components/RoleCards';
import { Footer } from '../components/Footer';
import { ConnectionStatus } from '../components/ConnectionStatus';
import './LandingPage.css';

export function LandingPage() {
  return (
    <div className="landing-page">
      <Navbar />
      <main>
        <Hero />
        <Features />
        <Workflow />
        <RoleCards />
      </main>
      <Footer />
      <ConnectionStatus />
    </div>
  );
}