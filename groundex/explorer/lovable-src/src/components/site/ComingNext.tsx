export function ComingNext({ title }: { title: string }) {
  return (
    <div className="mx-auto w-full max-w-[1200px] px-4 py-16 sm:px-6 sm:py-24">
      <h1 className="font-serif text-4xl tracking-tight text-foreground sm:text-5xl">{title}</h1>
      <p className="mt-4 text-base text-muted-foreground">Coming next</p>
    </div>
  );
}
