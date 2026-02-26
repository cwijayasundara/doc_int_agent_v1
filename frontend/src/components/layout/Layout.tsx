import { Outlet, useLocation } from 'react-router-dom';
import Sidebar from './Sidebar';

const pageTitles: Record<string, string> = {
  '/': 'Dashboard',
  '/upload': 'Upload Documents',
  '/documents': 'Documents',
  '/review': 'Review Queue',
  '/search': 'Search & Chat',
  '/evolution': 'Evolution Dashboard',
  '/settings': 'Settings',
};

function getPageTitle(pathname: string): string {
  if (pageTitles[pathname]) return pageTitles[pathname];
  if (pathname.startsWith('/documents/')) return 'Document Detail';
  if (pathname.startsWith('/review/')) return 'Document Review';
  return 'Doc Intelligence';
}

export default function Layout() {
  const location = useLocation();
  const title = getPageTitle(location.pathname);

  return (
    <div className="flex min-h-screen">
      <Sidebar />
      <div className="flex-1 flex flex-col">
        <header className="h-14 bg-white border-b border-gray-200 flex items-center px-6 shrink-0">
          <h2 className="text-lg font-semibold text-gray-800">{title}</h2>
        </header>
        <main className="flex-1 p-6 overflow-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
