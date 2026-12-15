import PageHelp from './PageHelp'

export default function PageHeader({ title, subtitle, helpKey, actions }) {
  return (
    <header className="flex flex-col md:flex-row md:items-end justify-between gap-gutter-md">
      <div>
        <div className="flex items-center gap-2">
          <h1 className="font-headline text-headline-lg text-text-primary">{title}</h1>
          {helpKey && <PageHelp helpKey={helpKey} />}
        </div>
        {subtitle && <p className="text-body-md text-text-secondary mt-1">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2.5">{actions}</div>}
    </header>
  )
}
