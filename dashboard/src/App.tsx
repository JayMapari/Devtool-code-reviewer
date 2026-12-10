import { useEffect, useState } from 'react';
import './repository.css';

const API = import.meta.env.VITE_API_BASE ?? 'http://localhost:8000';
const APP_SLUG = import.meta.env.VITE_GITHUB_APP_SLUG || '';
type Installation = { installation_id: number; account_login: string; account_type: string };
type Repository = { repository_id: number; full_name: string; enabled: boolean };
type Finding = { severity: string; title: string; file: string; line: number; rationale: string };
type Review = { id: number; repository: string; pull_number: number; head_sha: string; state: string; summary: string; findings: Finding[]; created_at: string };

async function get<T>(path: string): Promise<T> {
  const response = await fetch(`${API}${path}`, { credentials: 'include' });
  if (response.status === 401) throw new Error('Sign in with GitHub to view team reviews.');
  if (!response.ok) throw new Error(`Request failed (${response.status})`);
  return response.json();
}

export default function App() {
  const [installations, setInstallations] = useState<Installation[]>([]);
  const [repositories, setRepositories] = useState<Repository[]>([]);
  const [reviews, setReviews] = useState<Review[]>([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      get<Installation[]>('/api/installations'),
      get<Review[]>('/api/reviews'),
      get<Repository[]>('/api/repositories'),
    ])
      .then(([connected, recent, repos]) => {
        setInstallations(connected);
        setReviews(recent);
        setRepositories(repos);
      })
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  async function toggleRepository(repository: Repository) {
    const response = await fetch(`${API}/api/repositories/${repository.repository_id}`, {
      method: 'PATCH',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ enabled: !repository.enabled }),
    });
    if (!response.ok) {
      setError(`Could not update ${repository.full_name}`);
      return;
    }
    setRepositories(items => items.map(item => item.repository_id === repository.repository_id
      ? { ...item, enabled: !repository.enabled }
      : item));
  }

  const installUrl = APP_SLUG ? `https://github.com/apps/${APP_SLUG}/installations/new` : '';
  return <main className="shell">
    <header className="topbar">
      <a className="brand" href="/"><span className="brand-mark">{'{ }'}</span><span>CODE<span className="accent">INTEL</span></span></a>
      <a className="signin" href={`${API}/auth/github`}>Sign in with GitHub <span>↗</span></a>
    </header>

    <section className="hero">
      <div className="eyebrow"><i /> PYTHON PULL REQUEST REVIEW</div>
      <h1>Ship with a second<br/><span>set of eyes.</span></h1>
      <p>Focused, advisory reviews for the Python changes your team ships. Findings land where they belong: right on the pull request.</p>
      <div className="hero-actions">
        <a className="primary" href={`${API}/auth/github`}>Connect with GitHub <span>→</span></a>
        <span className="quiet">Advisory by default · Never blocks a merge</span>
      </div>
    </section>

    <section className="dashboard">
      <div className="section-head">
        <div><div className="eyebrow">TEAM CONSOLE</div><h2>Review activity</h2></div>
        <div className="live"><i/> LIVE OVERVIEW</div>
      </div>
      {loading ? <div className="empty">Loading your workspace…</div> : error ? <div className="empty">
        <span className="empty-icon">⌁</span><strong>Connect your GitHub account</strong><span>{error}</span>
        <a className="primary compact" href={`${API}/auth/github`}>Sign in with GitHub <span>→</span></a>
      </div> : <>
        <div className="stats">
          <div className="stat"><span>CONNECTED ACCOUNTS</span><strong>{installations.length.toString().padStart(2, '0')}</strong><small>GitHub installations</small></div>
          <div className="stat"><span>RECENT REVIEWS</span><strong>{reviews.length.toString().padStart(2, '0')}</strong><small>Last 30 days</small></div>
          <div className="stat"><span>FINDINGS</span><strong>{reviews.reduce((n, r) => n + r.findings.length, 0).toString().padStart(2, '0')}</strong><small>For your team to review</small></div>
        </div>

        <div className="columns">
          <div className="panel">
            <div className="panel-head"><div><span className="eyebrow">CONNECTED</span><h3>GitHub accounts</h3></div><span className="count">{installations.length}</span></div>
            {installations.map(item => <div className="account" key={item.installation_id}>
              <span className="avatar">{item.account_login.slice(0, 1).toUpperCase()}</span>
              <span><strong>{item.account_login}</strong><small>{item.account_type || 'GitHub'} · Installation {item.installation_id}</small></span>
              <i className="status-dot"/>
            </div>)}
            {!installations.length && <div className="panel-empty">No installations yet. {installUrl ? <a className="install-link" href={installUrl}>Install the GitHub App →</a> : 'Configure GITHUB_APP_SLUG to show the install link.'}</div>}
            <div className="repo-head"><span className="eyebrow">REPOSITORIES</span><span className="count">{repositories.length}</span></div>
            {repositories.map(repository => <div className="account" key={repository.repository_id}>
              <span className="avatar">⌘</span>
              <span><strong>{repository.full_name}</strong><small>{repository.enabled ? 'Reviews enabled' : 'Reviews paused'}</small></span>
              <button className={`toggle ${repository.enabled ? 'on' : ''}`} onClick={() => toggleRepository(repository)} aria-label={`${repository.enabled ? 'Pause' : 'Enable'} reviews for ${repository.full_name}`}><i/></button>
            </div>)}
            {!!installations.length && installUrl && <div className="panel-action"><a className="install-link" href={installUrl}>Manage GitHub repositories →</a></div>}
          </div>

          <div className="panel">
            <div className="panel-head"><div><span className="eyebrow">LATEST</span><h3>Pull request reviews</h3></div><span className="count">{reviews.length}</span></div>
            {reviews.length ? <div className="review-list">{reviews.map(review => <article className="review" key={review.id}>
              <div className="review-top"><strong>{review.repository}</strong><span className={`pill ${review.state}`}>{review.state}</span></div>
              <div className="review-title">Pull request #{review.pull_number} <span>· {review.head_sha}</span></div>
              <p>{review.summary || 'Review queued.'}</p>
              <div className="review-foot"><span>{review.findings.length} finding{review.findings.length === 1 ? '' : 's'}</span><time>{new Date(review.created_at).toLocaleString()}</time></div>
              {review.findings.slice(0, 3).map((finding, index) => <div className="finding" key={index}>
                <span className={`severity ${finding.severity}`}/><span><strong>{finding.title}</strong><small>{finding.file}:{finding.line} · {finding.rationale}</small></span>
              </div>)}
            </article>)}</div> : <div className="panel-empty">Reviews appear here when a connected Python pull request changes.</div>}
          </div>
        </div>
      </>}
    </section>

    <footer><span>CODE<span className="accent">INTEL</span> <span className="copyright">· BUILT FOR THE PEOPLE WHO BUILD</span></span><span>Python-first <b/> GitHub-native <b/> Human-led</span></footer>
  </main>;
}
