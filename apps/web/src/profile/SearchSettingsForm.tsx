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
  return {...settings, skills: settings.skills.join(", "), salaryMin: settings.salaryMin?.toString() ?? ""};
}

export function SearchSettingsForm() {
  const [draft, setDraft] = useState(() => toDraft(loadSearchSettings()));
  const [saved, setSaved] = useState(false);

  function updateDraft<Field extends keyof SearchSettingsDraft>(field: Field, value: SearchSettingsDraft[Field]) {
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
          <span>Страна</span>
          <input
            name="country"
            placeholder="Например, Россия"
            value={draft.country}
            onChange={(event) => updateDraft("country", event.target.value)}
          />
        </label>
        <label className="settings-field">
          <span>Город</span>
          <input
            name="city"
            placeholder="Например, Новосибирск"
            value={draft.city}
            onChange={(event) => updateDraft("city", event.target.value)}
          />
        </label>
        <label className="settings-field">
          <span>Зарплата от, ₽ в месяц</span>
          <input
            type="number"
            inputMode="numeric"
            min="0"
            max={Number.MAX_SAFE_INTEGER}
            step="1"
            name="salaryMin"
            placeholder="Например, 90000"
            value={draft.salaryMin}
            onChange={(event) => updateDraft("salaryMin", event.target.value)}
          />
        </label>
      </div>
      <fieldset className="settings-formats">
        <legend>Формат работы</legend>
        <div>
          {employmentOptions.map(({value, label}) => (
            <label key={value}>
              <input
                type="checkbox"
                name="employmentTypes"
                value={value}
                checked={draft.employmentTypes.includes(value)}
                onChange={(event) => updateDraft("employmentTypes", event.target.checked
                  ? [...draft.employmentTypes, value]
                  : draft.employmentTypes.filter((format) => format !== value))}
              />
              {label}
            </label>
          ))}
        </div>
      </fieldset>
      <div className="settings-actions">
        <button type="submit" className="button button-secondary">Сохранить настройки</button>
        <p className="profile-note" role="status">{saved ? "Настройки сохранены" : ""}</p>
      </div>
    </form>
  );
}
