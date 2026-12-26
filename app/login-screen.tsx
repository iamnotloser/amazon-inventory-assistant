export default function LoginScreen() {
  return (
    <main className="login-page">
      <div className="login-shell">
        <section className="login-story" aria-label="库存与补货工作台介绍">
          <div className="login-brand"><span className="login-brand-icon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none"><path d="M4 5h16v14H4zM4 10h16M9 5v14M15 5v14" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round"/></svg></span><span><strong>STOCKWISE</strong><small>库存与补货决策</small></span></div>
          <div className="login-story-copy"><span className="login-eyebrow">INVENTORY INTELLIGENCE</span><h1>让每一次备货，<br/>都更有把握。</h1><p>看清库存变化，提前规划采购与发货，<br className="login-desktop-break"/>让补货决策更从容。</p></div>
          <div className="login-illustration" aria-hidden="true"><div className="login-illustration-head"><span>库存规划</span><span>● ● ●</span></div><div className="login-illustration-chart"><span/><span/><span/><span/><span/><span/><span/><span/><svg viewBox="0 0 360 100" preserveAspectRatio="none"><path d="M0 79 C42 78 56 58 95 64 S150 79 182 50 S235 56 270 35 S330 38 360 12" fill="none" stroke="currentColor" strokeWidth="3"/></svg></div><div className="login-illustration-foot"><span>库存洞察</span><span>补货建议</span><span>物流比较</span></div></div>
          <div className="login-story-bottom">为更清晰的库存决策而设计 <span>STOCKWISE / WORKSPACE</span></div>
        </section>
        <section className="login-content" aria-labelledby="login-title">
          <div className="login-mobile-brand">STOCKWISE <span>库存与补货决策</span></div>
          <div className="login-content-inner"><div className="login-welcome-label"><span/> WORKSPACE</div><h2 id="login-title">欢迎回来</h2><p className="login-subtitle">登录库存与补货工作台，继续查看你的商品和备货计划。</p><div className="login-divider"/><div className="login-instruction">使用飞书账号登录</div><p className="login-help">请使用已授权的飞书账号继续。</p><a className="login-button" href="/api/auth/login"><span>使用飞书登录</span><svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M5 12h14m-5-5 5 5-5 5" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"/></svg></a><div className="login-demo"><span className="login-demo-dot"/>本机演示环境 · 当前使用模拟数据</div></div>
          <div className="login-footer">库存与补货工作台 <span>·</span> STOCKWISE</div>
        </section>
      </div>
    </main>
  );
}
