import { footer } from '../data/content';
import logo from '../assets/ringcraft-logo.png';
import { GitHubIcon } from './Icons';

export default function Footer() {
  return (
    <footer className="site-footer">
      <div className="container footer-grid">
        <div className="footer-brand">
          <img
            className="logo-blend"
            src={logo}
            alt="RingCraft, installable agentic workflows"
            width={190}
            height={54}
            loading="lazy"
          />
          <p>{footer.blurb}</p>
        </div>
        {footer.columns.map((col) => (
          <nav key={col.title} aria-label={col.title}>
            <h3>{col.title}</h3>
            <ul>
              {col.links.map((link) => (
                <li key={link.label}>
                  {'external' in link && link.external ? (
                    <a
                      href={link.href}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="footer-ext"
                    >
                      <GitHubIcon />
                      <span>{link.label}</span>
                    </a>
                  ) : (
                    <a href={link.href}>{link.label}</a>
                  )}
                </li>
              ))}
            </ul>
          </nav>
        ))}
      </div>
      <div className="container footer-legal">
        <p>&copy; {new Date().getFullYear()} RingCraft · Team Avengers_Assemble.</p>
        <p>{footer.legal}</p>
      </div>
    </footer>
  );
}
