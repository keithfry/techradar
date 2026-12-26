// Remembers the podcast playback speed across every Tech Radar page.
// A cookie rather than localStorage, because localStorage is separate for
// keithfry.net and www.keithfry.net.
(function () {
  const audio = document.querySelector('.podcast-player audio');
  if (!audio) return;

  const NAME = 'radar_speed';
  // The folder this file is served from, so the cookie covers every topic.
  const path = new URL('.', document.currentScript.src).pathname;
  const domain = /(^|\.)keithfry\.net$/.test(location.hostname) ? '; domain=keithfry.net' : '';
  const secure = location.protocol === 'https:' ? '; secure' : '';

  function saved() {
    const match = document.cookie.match(/(?:^|; )radar_speed=([^;]*)/);
    const rate = match ? Number(match[1]) : NaN;
    return rate >= 0.25 && rate <= 4 ? rate : null;
  }

  function save(rate) {
    document.cookie = `${NAME}=${rate}; path=${path}; max-age=31536000; samesite=lax${domain}${secure}`;
  }

  function apply() {
    const rate = saved();
    if (rate === null) return;
    // Loading the audio resets playbackRate to defaultPlaybackRate, so set both.
    audio.defaultPlaybackRate = rate;
    audio.playbackRate = rate;
    save(rate); // Restart the one-year expiry.
  }

  apply();
  audio.addEventListener('ratechange', () => {
    const rate = audio.playbackRate;
    if (!(rate >= 0.25 && rate <= 4)) return;
    if (audio.defaultPlaybackRate !== rate) audio.defaultPlaybackRate = rate;
    save(rate);
  });
  // Back and forward can restore a page as it was, with an older speed.
  window.addEventListener('pageshow', e => { if (e.persisted) apply(); });
})();
