import { useEffect, useState, type ReactNode } from 'react';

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

function Icon({ name }: { name: 'github' | 'arrow' | 'repo' | 'spark' | 'clock' | 'check' | 'alert' | 'refresh' }) {
  const paths: Record<typeof name, ReactNode> = {
    github: <><path d="M9 19c-4.3 1.4-4.3-2.5-6-3m12 6v-3.9a3.4 3.4 0 0 0-.9-2.7c3 0 6.2-1.5 6.2-6.7a5.2 5.2 0 0 0-1.4-3.6 4.8 4.8 0 0 0-.1-3.6s-1.2-.4-3.8 1.4a13.3 13.3 0 0 0-6.9 0C5.5 1.1 4.3 1.5 4.3 1.5a4.8 4.8 0 0 0-.1 3.6 5.2 5.2 0 0 0-1.4 3.6c0 5.2 3.2 6.7 6.2 6.7A3.4 3.4 0 0 0 8 18v4"/></>,
    arrow: <><path d="M5 12h14"/><path d="m12 5 7 7-7 7"/></>,
    repo: <><path d="M4 4.5A2.5 2.5 0 0 1 6.5 2H20v16H6.5A2.5 2.5 0 0 0 4 20.5z"/><path d="M4 4.5v16M8 6h8M8 10h7"/></>,
    spark: <><path d="m12 3 1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/><path d="m19 14 .9 2.1L22 17l-2.1.9L19 20l-.9-2.1L16 17l2.1-.9z"/></>,
    clock: <><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></>,
    check: <><path d="m5 12 4 4L19 6"/></>,
    alert: <><path d="M10.3 3.9 2.5 18a2 2 0 0 0 1.8 3h15.4a2 2 0 0 0 1.8-3L13.7 3.9a2 2 0 0 0-3.4 0Z"/><path d="M12 9v4m0 4h.01"/></>,
    refresh: <><path d="M20 7v5h-5"/><path d="M4 17v-5h5"/><path d="M5.6 9A7 7 0 0 1 18 6l2 6M4 12l2 6a7 7 0 0 0 12.4-3"/></>,
  };
  return <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">{paths[name]}</svg>;
}

export default function App() {
  const [installations, setInstallations] = useState<Installation[]>([]);
  const [repositories, setRepositories] = useState<Repository[]>([]);
  const [reviews, setReviews] = useState<Review[]>([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [updatingRepo, setUpdatingRepo] = useState<number | null>(null);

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
      .catch((e: Error) => setError(e.message === 'Failed to fetch'
        ? 'Can’t reach the backend at localhost:8000. Make sure it is running, then reload this page.'
        : e.message))
      .finally(() => setLoading(false));
  }, []);

  async function toggleRepository(repository: Repository) {
    setUpdatingRepo(repository.repository_id);
    setError('');
    try {
      const response = await fetch(`${API}/api/repositories/${repository.repository_id}`, {
        method: 'PATCH', credentials: 'include', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ enabled: !repository.enabled }),
      });
      if (!response.ok) throw new Error(`Could not update ${repository.full_name}`);
      setRepositories(items => items.map(item => item.repository_id === repository.repository_id
        ? { ...item, enabled: !repository.enabled } : item));
    } catch (e) { setError((e as Error).message); }
    finally { setUpdatingRepo(null); }
  }

  const installUrl = APP_SLUG ? `https://github.com/apps/${APP_SLUG}/installations/new` : '';
  const findingsCount = reviews.reduce((total, review) => total + review.findings.length, 0);
  const showAuthAction = !error || error.startsWith('Sign in');

  return <main className="app-shell">
    <aside className="sidebar">
      <a className="brand" href="#overview" aria-label="Reviewdesk home"><span className="brand-symbol"><Icon name="spark"/></span><span>review<span>desk</span></span></a>
      <div className="workspace-label">WORKSPACE</div>
      <nav className="side-nav" aria-label="Main navigation">
        <a className="nav-item active" href="#overview" aria-label="Overview"><span className="nav-icon"><Icon name="repo"/></span>Overview</a>
        <a className="nav-item" href="#reviews" aria-label="Pull requests"><span className="nav-icon"><Icon name="check"/></span>Pull requests<span className="nav-count">{reviews.length}</span></a>
        <a className="nav-item" href="#repositories" aria-label="Repositories"><span className="nav-icon"><Icon name="github"/></span>Repositories<span className="nav-count">{repositories.length}</span></a>
      </nav>
      <div className="sidebar-bottom">
        <div className="sidebar-note"><span className="note-icon"><Icon name="spark"/></span><strong>Reviews that help you ship</strong><p>AI insights, kept advisory and human-led.</p></div>
        <div className="sidebar-foot"><span className="online-dot"/>Human-led reviews</div>
      </div>
    </aside>

    <div className="main-area" id="overview">
      <header className="topbar">
        <div className="breadcrumb">Workspace <span>/</span> <strong>Overview</strong></div>
        {showAuthAction && <a className="top-signin" href={`${API}/auth/github`}><Icon name="github"/> Sign in with GitHub <Icon name="arrow"/></a>}
      </header>
      <div className="content">
        <section className="welcome-row">
          <div><div className="eyebrow"><span className="eyebrow-line"/> DEVELOPER WORKSPACE</div><h1>Good code deserves<br className="desktop-break"/> a second look<span>.</span></h1><p>Your team’s Python pull requests, reviewed with care.</p></div>
          {showAuthAction && <a className="connect-button" href={`${API}/auth/github`}><Icon name="github"/> Connect GitHub <Icon name="arrow"/></a>}
        </section>

        {error && !loading && <div className="notice"><Icon name="alert"/><span>{error}</span></div>}

        {loading ? <div className="loading-card"><span className="loading-spinner"/><span>Loading your workspace…</span></div> : error ? <section className="connect-state">
          <span className="connect-art"><Icon name={error.startsWith('Sign in') ? 'github' : 'alert'}/></span><div className="eyebrow">{error.startsWith('Sign in') ? 'GET STARTED' : 'BACKEND CONNECTION'}</div><h2>{error.startsWith('Sign in') ? 'Connect your GitHub workspace' : 'Waiting for the backend'}</h2><p>{error}</p>{error.startsWith('Sign in') ? <a className="connect-button" href={`${API}/auth/github`}><Icon name="github"/> Sign in with GitHub <Icon name="arrow"/></a> : <button className="connect-button" onClick={() => window.location.reload()}><Icon name="refresh"/> Check again</button>}
        </section> : <>
          <section className="metric-grid" aria-label="Review overview">
            <article className="metric-card"><div className="metric-top"><span>INSTALLATIONS</span><span className="metric-icon purple"><Icon name="github"/></span></div><strong>{installations.length.toString().padStart(2, '0')}</strong><small>GitHub accounts connected</small></article>
            <article className="metric-card"><div className="metric-top"><span>REVIEWS THIS MONTH</span><span className="metric-icon blue"><Icon name="repo"/></span></div><strong>{reviews.length.toString().padStart(2, '0')}</strong><small>Recent pull request reviews</small></article>
            <article className="metric-card"><div className="metric-top"><span>FINDINGS TO REVIEW</span><span className="metric-icon amber"><Icon name="alert"/></span></div><strong>{findingsCount.toString().padStart(2, '0')}</strong><small>Suggestions for your team</small></article>
          </section>

          <section className="workspace-grid">
            <article className="card repositories-card" id="repositories">
              <div className="card-heading"><div><div className="eyebrow">YOUR WORKSPACE</div><h2>Repositories</h2></div><span className="count-badge">{repositories.length}</span></div>
              {!!installations.length && <div className="installation-list"><div className="subsection-label">CONNECTED ACCOUNTS</div>{installations.map(item => <div className="installation-row" key={item.installation_id}><span className="installation-avatar">{item.account_login.slice(0, 1).toUpperCase()}</span><span><strong>{item.account_login}</strong><small>{item.account_type || 'GitHub account'}</small></span><span className="connected-badge"><i/>Connected</span></div>)}</div>}
              <div className="subsection-label repo-subsection">CONNECTED REPOSITORIES</div>
              {repositories.length ? <div className="repo-list">{repositories.map(repository => <div className="repo-row" key={repository.repository_id}>
                <span className="repo-avatar"><Icon name="repo"/></span><span className="repo-name"><strong>{repository.full_name}</strong><small><i className={repository.enabled ? 'repo-state enabled' : 'repo-state'}/>{repository.enabled ? 'Reviewing pull requests' : 'Reviews paused'}</small></span>
                <button className={`switch ${repository.enabled ? 'on' : ''}`} disabled={updatingRepo === repository.repository_id} onClick={() => toggleRepository(repository)} aria-label={`${repository.enabled ? 'Pause' : 'Enable'} reviews for ${repository.full_name}`} aria-pressed={repository.enabled}><i/></button>
              </div>)}</div> : <div className="empty-content"><span className="empty-illustration"><Icon name="repo"/></span><strong>No repositories connected</strong><p>Install the app on a GitHub repository to start reviewing pull requests.</p>{installUrl ? <a className="text-link" href={installUrl}>Install the GitHub App <Icon name="arrow"/></a> : <small>Ask your workspace admin to configure the GitHub App.</small>}</div>}
              {installations.length > 0 && installUrl && <div className="card-footer"><a className="text-link" href={installUrl}>Manage GitHub installations <Icon name="arrow"/></a></div>}
            </article>

            <article className="card reviews-card" id="reviews">
              <div className="card-heading"><div><div className="eyebrow">ACTIVITY</div><h2>Pull request reviews</h2></div><span className="range-label"><Icon name="clock"/> Last 30 days</span></div>
              {reviews.length ? <div className="review-list">{reviews.map(review => <article className="review-item" key={review.id}>
                <div className="review-title-row"><span className="review-repo"><Icon name="repo"/>{review.repository}</span><span className={`status-pill ${review.state.toLowerCase()}`}>{review.state}</span></div>
                <div className="pr-title">Pull request <strong>#{review.pull_number}</strong><code>{review.head_sha.slice(0, 7)}</code></div>
                <p className="review-summary">{review.summary || 'Review queued. Findings will appear here when ready.'}</p>
                <div className="review-meta"><span><Icon name="alert"/>{review.findings.length} finding{review.findings.length === 1 ? '' : 's'}</span><time>{new Date(review.created_at).toLocaleString()}</time></div>
                {review.findings.slice(0, 3).map((finding, index) => <div className="finding-row" key={index}><span className={`severity-mark ${finding.severity.toLowerCase()}`}/><span className="finding-copy"><strong>{finding.title}</strong><small><code>{finding.file}:{finding.line}</code><span>{finding.rationale}</span></small></span></div>)}
              </article>)}</div> : <div className="empty-content review-empty"><span className="empty-illustration blue"><Icon name="check"/></span><strong>It’s quiet in here</strong><p>Reviews will show up when a connected Python pull request is opened or updated.</p><a className="text-link" href="#repositories">Check connected repositories <Icon name="arrow"/></a></div>}
            </article>
          </section>
        </>}
        <footer className="page-footer"><span>REVIEWDESK <i/> BUILT FOR TEAMS THAT SHIP</span><span>Python-first <i/> GitHub-native <i/> Always advisory</span></footer>
      </div>
    </div>
  </main>;
}
