import { initializeApp } from 'https://www.gstatic.com/firebasejs/12.7.0/firebase-app.js'
import {
  getAuth,
  GoogleAuthProvider,
  signInWithPopup,
  createUserWithEmailAndPassword,
  signInWithEmailAndPassword
} from 'https://www.gstatic.com/firebasejs/12.7.0/firebase-auth.js';

  const firebaseConfig = {
    apiKey: "AIzaSyDdu5yRyGIBjQH0Ts07sxxMGvfiiU3fot0",
    authDomain: "campusassist-ai-2026.firebaseapp.com",
    projectId: "campusassist-ai-2026",
    storageBucket: "campusassist-ai-2026.firebasestorage.app",
    messagingSenderId: "876387548994",
    appId: "1:876387548994:web:45e63c7fbdc4ea6a5f92db"
  };

const app = initializeApp(firebaseConfig);
const auth = getAuth(app);
const provider = new GoogleAuthProvider();

export {
  auth,
  provider,
  signInWithPopup,
  createUserWithEmailAndPassword,
  signInWithEmailAndPassword
};
