const RELOADED = 'reloadedForPage';

// Each release replaces the page files, so a tab left open during an update asks for some that are gone.
// Reload once to get the current ones; if the page still fails, let the error screen show it.
const loadPage = load => load().then(
  page => {
    window.sessionStorage.removeItem(RELOADED);
    return page;
  },
  error => {
    if(window.sessionStorage.getItem(RELOADED)) {
      window.sessionStorage.removeItem(RELOADED);
      throw error;
    }
    window.sessionStorage.setItem(RELOADED, 'true');
    window.location.reload();
    return new Promise(() => {});
  }
);

export default loadPage;
