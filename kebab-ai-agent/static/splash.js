/* Décroche Chef — Écran de chargement
 * - S'affiche UNE SEULE FOIS par session (pas entre chaque page)
 * - Couleurs et style alignés sur le logo : fond crème, encre noire, accents rouge
 */
(function () {
  // Skip si déjà vu dans cette session
  try {
    if (sessionStorage.getItem('dc_splash_shown') === '1') return;
    sessionStorage.setItem('dc_splash_shown', '1');
  } catch (e) {}

  const CSS = `
    /* ---- Cache le petit logo du bandeau ---- */
    .brand-logo { display: none !important; }
    .brand { gap: 0 !important; }

    /* ---- Écran de chargement (fond papier / cartoon) ---- */
    .dc-splash {
      position: fixed;
      inset: 0;
      z-index: 99999;
      display: flex;
      align-items: center;
      justify-content: center;
      flex-direction: column;
      overflow: hidden;
      /* Fond crème comme une page de carnet */
      background:
        radial-gradient(circle at 25% 20%, #FFF8EC 0%, #FFF3DF 60%, #F5E8CC 100%);
      transition: opacity 0.5s ease, visibility 0.5s ease;
      font-family: 'Fredoka', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
      cursor: pointer;
    }
    .dc-splash.hide { opacity: 0; visibility: hidden; pointer-events: none; }

    /* Texture de "papier" — petits points en arrière-plan */
    .dc-splash::before {
      content: '';
      position: absolute;
      inset: 0;
      background-image:
        radial-gradient(circle, rgba(0,0,0,0.04) 1px, transparent 1px);
      background-size: 22px 22px;
      pointer-events: none;
    }

    /* Bordure crayonnée façon BD */
    .dc-splash::after {
      content: '';
      position: absolute;
      inset: 20px;
      border: 3px solid #1A1A1A;
      border-radius: 18px;
      pointer-events: none;
      opacity: 0.85;
      box-shadow: 4px 4px 0 #1A1A1A;
    }

    /* Trait pointillé qui tourne autour du logo */
    .dc-scribble {
      position: absolute;
      width: 260px;
      height: 260px;
      border: 3px dashed #1A1A1A;
      border-radius: 50%;
      animation: dc-spin 14s linear infinite;
      opacity: 0.35;
    }
    @keyframes dc-spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }

    /* Contenu principal centré */
    .dc-splash-content {
      position: relative;
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 22px;
      padding: 40px;
      z-index: 2;
    }

    /* Logo : un disque blanc avec contour noir épais comme un sticker BD */
    .dc-splash-logo {
      width: 210px;
      height: 210px;
      border-radius: 50%;
      overflow: hidden;
      background: #fff;
      border: 4px solid #1A1A1A;
      box-shadow: 6px 6px 0 #1A1A1A;
      animation: dc-logo-in 0.8s cubic-bezier(0.34, 1.56, 0.64, 1) both;
      position: relative;
    }
    @keyframes dc-logo-in {
      0%   { transform: scale(0) rotate(-180deg); opacity: 0; }
      70%  { transform: scale(1.08) rotate(6deg); opacity: 1; }
      100% { transform: scale(1) rotate(0deg); opacity: 1; }
    }
    .dc-splash-logo img {
      width: 100%;
      height: 100%;
      object-fit: cover;
      display: block;
    }

    /* Petites étoiles BD autour du logo */
    .dc-deco-star {
      position: absolute;
      color: #E63946;
      font-size: 30px;
      font-weight: 900;
      animation: dc-twinkle 1.6s ease-in-out infinite;
      opacity: 0;
      text-shadow: 2px 2px 0 #1A1A1A;
    }
    .dc-deco-star.s1 { top: -10px; right: -15px; animation-delay: 0.9s; }
    .dc-deco-star.s2 { top: 40px; left: -25px; animation-delay: 1.1s; font-size: 22px; color: #1A1A1A; }
    .dc-deco-star.s3 { bottom: -8px; left: 30px; animation-delay: 1.3s; font-size: 26px; color: #E63946; }
    @keyframes dc-twinkle {
      0%   { opacity: 0; transform: scale(0) rotate(0deg); }
      50%  { opacity: 1; transform: scale(1.2) rotate(180deg); }
      100% { opacity: 0.85; transform: scale(1) rotate(360deg); }
    }

    /* Titre "DÉCROCHE CHEF" en encre noire + accent rouge */
    .dc-splash-title {
      font-family: 'Fredoka', sans-serif;
      font-size: clamp(38px, 7vw, 62px);
      font-weight: 700;
      color: #1A1A1A;
      letter-spacing: -1px;
      line-height: 1;
      margin: 0;
      display: flex;
      align-items: center;
      gap: 14px;
      animation: dc-slide-up 0.6s 0.4s cubic-bezier(0.34, 1.4, 0.64, 1) both;
      text-transform: uppercase;
    }
    .dc-splash-title .accent { color: #E63946; }
    .dc-equals {
      color: #E63946;
      font-weight: 700;
      animation: dc-bounce 1.2s ease-in-out infinite;
    }
    .dc-equals.left  { animation-delay: 0s; }
    .dc-equals.right { animation-delay: 0.15s; }
    @keyframes dc-bounce {
      0%, 100% { transform: translateY(0); }
      50%      { transform: translateY(-8px); }
    }

    /* Tagline manuscrite */
    .dc-splash-tagline {
      font-family: 'Caveat', cursive;
      font-size: clamp(20px, 2.6vw, 26px);
      color: #555;
      font-weight: 600;
      margin: 0;
      animation: dc-slide-up 0.6s 0.6s cubic-bezier(0.34, 1.4, 0.64, 1) both;
    }
    @keyframes dc-slide-up {
      from { opacity: 0; transform: translateY(20px); }
      to   { opacity: 1; transform: translateY(0); }
    }

    /* 3 points de chargement noirs/rouges */
    .dc-dots {
      display: flex;
      gap: 12px;
      margin-top: 6px;
      animation: dc-slide-up 0.5s 0.8s both;
    }
    .dc-dots span {
      width: 13px;
      height: 13px;
      border-radius: 50%;
      border: 2px solid #1A1A1A;
      animation: dc-dot 1.2s ease-in-out infinite both;
    }
    .dc-dots span:nth-child(1) { background: #E63946; animation-delay: -0.32s; }
    .dc-dots span:nth-child(2) { background: #FFF; animation-delay: -0.16s; }
    .dc-dots span:nth-child(3) { background: #1A1A1A; }
    @keyframes dc-dot {
      0%, 80%, 100% { transform: scale(0.5); opacity: 0.5; }
      40%           { transform: scale(1.1); opacity: 1; }
    }

    /* Pied de page */
    .dc-skip-hint {
      position: absolute;
      bottom: 36px;
      left: 50%;
      transform: translateX(-50%);
      font-family: 'Caveat', cursive;
      font-size: 17px;
      color: #1A1A1A;
      opacity: 0;
      animation: dc-fade-in 0.4s 1.4s forwards;
      letter-spacing: 0.5px;
      background: #FFF;
      padding: 4px 14px;
      border-radius: 14px;
      border: 2px solid #1A1A1A;
      box-shadow: 2px 2px 0 #1A1A1A;
    }
    @keyframes dc-fade-in { to { opacity: 0.85; } }

    /* Coins décoratifs (étoiles BD) */
    .dc-corner-deco {
      position: absolute;
      font-family: 'Fredoka', sans-serif;
      font-size: 32px;
      color: #1A1A1A;
      font-weight: 700;
      opacity: 0.15;
    }
    .dc-corner-deco.tl { top: 50px; left: 50px; transform: rotate(-15deg); }
    .dc-corner-deco.tr { top: 50px; right: 50px; transform: rotate(15deg); }
    .dc-corner-deco.bl { bottom: 50px; left: 50px; transform: rotate(15deg); }
    .dc-corner-deco.br { bottom: 50px; right: 50px; transform: rotate(-15deg); }

    /* Responsive */
    @media (max-width: 600px) {
      .dc-splash-logo { width: 160px; height: 160px; }
      .dc-scribble { width: 210px; height: 210px; }
      .dc-corner-deco { display: none; }
      .dc-splash::after { inset: 12px; border-radius: 14px; }
    }
  `;

  const HTML = `
    <span class="dc-corner-deco tl">★</span>
    <span class="dc-corner-deco tr">✦</span>
    <span class="dc-corner-deco bl">✦</span>
    <span class="dc-corner-deco br">★</span>
    <div class="dc-splash-content">
      <div class="dc-scribble"></div>
      <div class="dc-splash-logo">
        <img src="/static/logo.png" alt="Décroche Chef" />
      </div>
      <span class="dc-deco-star s1">✦</span>
      <span class="dc-deco-star s2">★</span>
      <span class="dc-deco-star s3">✦</span>
      <h1 class="dc-splash-title">
        <span class="dc-equals left">=</span>
        <span>Décroche</span>
        <span class="accent">Chef</span>
        <span class="dc-equals right">=</span>
      </h1>
      <p class="dc-splash-tagline">L'IA qui décroche le téléphone pour vous</p>
      <div class="dc-dots"><span></span><span></span><span></span></div>
      <div class="dc-skip-hint">cliquez pour passer</div>
    </div>
  `;

  function init() {
    const style = document.createElement('style');
    style.textContent = CSS;
    document.head.appendChild(style);

    const splash = document.createElement('div');
    splash.className = 'dc-splash';
    splash.innerHTML = HTML;
    document.body.insertBefore(splash, document.body.firstChild);

    const hide = () => {
      splash.classList.add('hide');
      setTimeout(() => splash.remove(), 600);
    };
    const timer = setTimeout(hide, 2200);
    splash.addEventListener('click', () => {
      clearTimeout(timer);
      hide();
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
