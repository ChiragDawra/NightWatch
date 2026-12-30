import { Suspense, lazy } from 'react';
import { Shell } from './ui/Shell.jsx';

// ?verify=rooftop|mainstreet keeps the TASK-003 asset verification scene
// reachable for its Playwright spec; everything else is the game.
const VerifyApp = lazy(() => import('./VerifyApp.jsx'));

export default function App() {
  const verify = new URLSearchParams(window.location.search).get('verify');
  if (!verify) return <Shell />;
  return (
    <Suspense fallback={null}>
      <VerifyApp which={verify} />
    </Suspense>
  );
}
