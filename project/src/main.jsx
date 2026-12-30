import { createRoot } from 'react-dom/client';
import './ui/ui.css';
import App from './App.jsx';

// No StrictMode: its double mount would build the GPU scene, the audio graph
// and the input listeners twice on every development load.
createRoot(document.getElementById('root')).render(<App />);
