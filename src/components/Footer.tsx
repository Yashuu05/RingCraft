import { footer } from '../data/content';
import logo from '../assets/ringcraft-logo.png';

export default function Footer() {
  return (
    <footer className="site-footer">
      <div className="container footer-grid">
        <div className="footer-brand">
          <img className="logo-blend" src={logo} alt="RingCraft, agentic automation" width={190} />
          <p>{footer.blurb}</p>
        </div>
        {footer.columns.map((col) => (
          <nav key={col.title} aria-label={col.title}>
            <h3>{col.title}</h3>
            <ul>
              {col.links.map((link) => (
                <li key={link.label}>
                  <a href={link.href}>{link.label}</a>
                </li>
              ))}
            </ul>
          </nav>
        ))}
      </div>
      <div className="container footer-legal">
        <p>
          &copy; {new Date().getFullYear()} RingCraft. All rights reserved.
        </p>
        <p>{footer.legal}</p>
      </div>
    </footer>
  );
}
