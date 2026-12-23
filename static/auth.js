
const originalFetch = window.fetch.bind(window);
const ready = originalFetch("/config")
    .then(r => r.json())
    .then(c => supabase.createClient(c.url, c.key));

// Adds the login token to every request your app makes
window.fetch = async (url, options = {}) => {
    if (typeof url !== "string" || !url.startsWith("/")) return originalFetch(url, options);

    const { data } = await (await ready).auth.getSession();
    if (!data.session) {
        location.replace("/static/login.html");
        return new Promise(() => {});
    }

    const headers = new Headers(options.headers);
    headers.set("Authorization", `Bearer ${data.session.access_token}`);
    return originalFetch(url, { ...options, headers });
};

async function logout() {
    await (await ready).auth.signOut();
    location.replace("/static/login.html");
}