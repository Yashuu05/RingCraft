import { footer } from '../data/content';
import BrandLogo from './BrandLogo';
import { GitHubIcon } from './Icons';

export default function Footer() {
  return (
    <footer className="site-footer">
      <div className="container footer-grid">
        <div className="footer-brand">
          <BrandLogo variant="full" lazy />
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
