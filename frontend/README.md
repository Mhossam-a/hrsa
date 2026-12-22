# Mobile app source

Vue 3 + Vite. The built files are committed in `ksa_leave_tickets/public/mobile`, so a site does not need Node.

After changing anything here:

```bash
cd frontend
npm ci
npx vite build
bench build --app ksa_leave_tickets
```

Server side: `ksa_leave_tickets/ksa_mobile_app/api`. Texts: `src/locales/ar.js` and `src/locales/en.js`.
