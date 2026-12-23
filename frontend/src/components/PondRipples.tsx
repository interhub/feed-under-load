const RINGS = Array.from({ length: 14 }, (_, index) => index);

export default function PondRipples() {
  return (
    <svg className="ripples" data-testid="ripples" viewBox="0 0 400 400" aria-hidden="true">
      {RINGS.map((ring) => (
        <ellipse
          key={ring}
          cx={200}
          cy={200}
          rx={24 + ring * 13}
          ry={10 + ring * 6}
          style={{ animationDelay: `${ring * -0.45}s` }}
        />
      ))}
      <circle className="ripples-duck" cx={200} cy={192} r={11} />
    </svg>
  );
}
