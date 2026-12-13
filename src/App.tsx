import Header from './components/Header';
import Hero from './components/Hero';
import Problem from './components/Problem';
import Journey from './components/Journey';
import Safety from './components/Safety';
import Package from './components/Package';
import Languages from './components/Languages';
import Flagship from './components/Flagship';
import Roadmap from './components/Roadmap';
import CallToAction from './components/CallToAction';
import Footer from './components/Footer';

export default function App() {
  return (
    <>
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <Header />
      <main id="main">
        <Hero />
        <Problem />
        <Journey />
        <Safety />
        <Package />
        <Languages />
        <Flagship />
        <Roadmap />
        <CallToAction />
      </main>
      <Footer />
    </>
  );
}
