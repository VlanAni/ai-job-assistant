import { useState, type FormEvent } from "react";

import {
  employmentOptions,
  gradeOptions,
  loadSearchSettings,
  saveSearchSettings,
  type SearchSettings,
  type SearchSettingsDraft,
} from "../data/search-settings";

function toDraft(settings: SearchSettings): SearchSettingsDraft {
  return { ...settings, skills: settings.skills.join(", ") };
}

export function SearchSettingsForm() {
  const [draft, setDraft] = useState(() => toDraft(loadSearchSettings()));
  const [saved, setSaved] = useState(false);

  function updateDraft(field: keyof SearchSettingsDraft, value: string) {
    setDraft((current) => ({ ...current, [field]: value }));
    setSaved(false);
  }

  function handleSave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setDraft(toDraft(saveSearchSettings(draft)));
    setSaved(true);
  }

  return (
    <form className="profile-card" aria-labelledby="settings-heading" onSubmit={handleSave}>
      <h2 id="settings-heading">Настройки поиска</h2>
      <div className="settings-fields">
        <label className="settings-field">
          <span>Навыки</span>
          <input
            name="skills"
            placeholder="Например, Python, SQL"
            value={draft.skills}
            onChange={(event) => updateDraft("skills", event.target.value)}
          />
        </label>
        <label className="settings-field">
          <span>Грейд</span>
          <select
            name="grade"
            value={draft.grade}
            onChange={(event) => updateDraft("grade", event.target.value)}
          >
            <option value="">Любой грейд</option>
            {gradeOptions.map(({ value, label }) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </select>
        </label>
        <label className="settings-field">
          <span>Локация</span>
          <input
            name="location"
            value={draft.location}
            onChange={(event) => updateDraft("location", event.target.value)}
          />
        </label>
        <label className="settings-field">
          <span>Формат работы</span>
          <select
            name="employmentType"
            value={draft.employmentType}
            onChange={(event) => updateDraft("employmentType", event.target.value)}
          >
            <option value="">Любой формат</option>
            {employmentOptions.map(({ value, label }) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </select>
        </label>
      </div>
      <div className="settings-actions">
        <button type="submit" className="button button-secondary">Сохранить настройки</button>
        <p className="profile-note" role="status">{saved ? "Настройки сохранены" : ""}</p>
      </div>
    </form>
  );
}
