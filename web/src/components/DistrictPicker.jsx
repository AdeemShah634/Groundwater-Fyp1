// The list for choosing a district.

export default function DistrictPicker({ districts, selectedId, onSelect }) {
  return (
    <label className="picker">
      <span className="visually-hidden">District</span>
      <select value={selectedId ?? ""} onChange={(event) => onSelect(Number(event.target.value) || null)}>
        <option value="">Choose a district…</option>
        {districts.map((district) => (
          <option key={district.district_id} value={district.district_id}>
            {district.name}
          </option>
        ))}
      </select>
    </label>
  );
}
