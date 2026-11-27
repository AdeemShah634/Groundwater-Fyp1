// The study area as a plain drawing of the district outlines (Overview, step F2): no background map, nothing to click.
import { useMemo } from "react";

const WIDTH = 1000; // The drawing's own width; the page scales it to fit

/** Take the district shapes (GeoJSON from /api/boundaries); return the SVG path of each and the drawing's height.
 * East-west distances are shrunk by the cosine of the middle latitude, so the shapes keep their true proportions. */
function drawing(boundaries) {
  const points = boundaries.features.flatMap((feature) => feature.geometry.coordinates.flat(2));
  const longitudes = points.map(([longitude]) => longitude);
  const latitudes = points.map(([, latitude]) => latitude);
  const [west, east] = [Math.min(...longitudes), Math.max(...longitudes)];
  const [south, north] = [Math.min(...latitudes), Math.max(...latitudes)];
  const shrink = Math.cos((((south + north) / 2) * Math.PI) / 180);
  const scale = WIDTH / ((east - west) * shrink);
  const place = ([longitude, latitude]) =>
    `${((longitude - west) * shrink * scale).toFixed(1)},${((north - latitude) * scale).toFixed(1)}`;
  const paths = boundaries.features.map((feature) => ({
    id: feature.properties.district_id,
    d: feature.geometry.coordinates
      .flatMap((polygon) => polygon.map((ring) => `M${ring.map(place).join("L")}Z`))
      .join(""),
  }));
  return { paths, height: Math.ceil((north - south) * scale) };
}

export default function StudyAreaMap({ boundaries, label }) {
  const { paths, height } = useMemo(() => drawing(boundaries), [boundaries]);
  return (
    <svg className="study-area" viewBox={`0 0 ${WIDTH} ${height}`} role="img" aria-label={label}>
      {paths.map((path) => (
        <path key={path.id} d={path.d} />
      ))}
    </svg>
  );
}
