// Where the suggest page saves suggestions. Fill in ONE of these, then reload the page.
//
// 1. Supabase (free, works with a static page): Project Settings > API.
//    The "anon public" key is safe to put here: the database only lets it add suggestions.
//    Never put the "service_role" key here.
// 2. Your own copy of the Python app (`python -m brainrot serve`): its address, e.g.
//    "https://my-brainrot-server.example.com".
window.BRAINROT_CONFIG = {
  supabaseUrl: "",
  supabaseAnonKey: "",
  apiUrl: "",
};
