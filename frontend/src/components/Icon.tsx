const PATHS = {
  bulb: "M12 3a6 6 0 0 0-3.5 10.9c.7.5 1 1.300 1 2.100h5c0-.8.3-1.600 1-2.100A6 6 0 0 0 12 3zM9.500 19h5M10.500 22h3",
  scenes: "M12 3l2.500 5.500 6 .7-4.500 4 1.2 6-5.200-3-5.200 3 1.2-6-4.500-4 6-.7z",
  gradient: "M4 5h16v14H4zM9 5v14M14 5v14",
  clock: "M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16zM12 8v4.500l3 2",
  setup: "M4 7h10M18 7h2M16 5v4M4 17h2M10 17h10M8 15v4",
  power: "M12 3v8M7 6.500a7.500 7.500 0 1 0 10 0",
} as const;

export function Icon({ name }: { name: keyof typeof PATHS }) {
  return (
    <svg className="icon" viewBox="0 0 24 24" aria-hidden="true">
      <path d={PATHS[name]} />
    </svg>
  );
}
