export function Brand({ name }: { name: string }) {
  return (
    <div className="flex items-center gap-3 px-3">
      <span className="bg-accent h-8 w-1 rounded-full" aria-hidden />
      <span className="text-base leading-tight font-semibold text-white">{name}</span>
    </div>
  );
}
