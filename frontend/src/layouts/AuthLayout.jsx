import { Outlet } from 'react-router-dom'

export default function AuthLayout({ children }) {
  return (
    <main className="min-h-screen grid grid-cols-1 lg:grid-cols-12 bg-surface">
      <section className="hidden lg:flex lg:col-span-6 bg-sidebar text-on-primary-deep p-gutter-xl flex-col justify-between relative overflow-hidden">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-md bg-white/10 border border-white/15 flex items-center justify-center">
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path
                d="M12 2.5L4.5 5.8V11.6C4.5 16.6 7.7 21.1 12 22.5C16.3 21.1 19.5 16.6 19.5 11.6V5.8L12 2.5Z"
                stroke="#FFFFFF"
                strokeWidth="1.7"
                strokeLinejoin="round"
              />
              <path
                d="M8.5 12.2L10.8 14.5L15.6 9.6"
                stroke="#78A69A"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
          </div>
          <div>
            <span className="font-headline text-headline-md block leading-none">PayGuard</span>
            <span className="text-label-sm text-on-sidebar block mt-1">Payment Failure &amp; Fraud Intelligence</span>
          </div>
        </div>

        <div className="max-w-lg my-auto">
          <h1 className="font-display text-display-lg sm:text-[40px] sm:leading-[48px] tracking-tight text-on-primary-deep">
            Clarity across every payment rail and risk signal.
          </h1>
          <p className="text-body-md text-on-sidebar mt-4 leading-relaxed">
            Analyze UPI, card, wallet, and net-banking reliability separately from ML-assisted fraud risk indicators
            and human-reviewed investigation cases.
          </p>
          <div className="mt-6 inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-white/10 border border-white/15 text-label-md text-on-sidebar">
            <span className="w-2 h-2 rounded-full bg-primary" />
            <span>Demo environment · Synthetic INR workspace</span>
          </div>
        </div>

        <p className="text-label-sm text-on-sidebar/80">
          Fraud scores are risk indicators, not proof. Human disposition required.
        </p>
      </section>

      <section className="lg:col-span-6 flex items-center justify-center p-6 sm:p-10">
        {children ?? <Outlet />}
      </section>
    </main>
  )
}
