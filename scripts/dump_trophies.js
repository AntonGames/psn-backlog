// Разовая выгрузка времени трофеев по указанным спискам (в том числе закрытым на 100%).
// Запуск: PSN_NPSSO=<токен> PSN_IDS="NPWR05254_00 NPWR09396_00" node scripts/dump_trophies.js
// Печатает в лог, ничего не сохраняет. Токен не выводится.
const psn = require('psn-api');
const TARGET = process.env.PSN_TARGET || 'Anton_games337';
const IDS = (process.env.PSN_IDS || '').split(/\s+/).filter(Boolean);
const LANG = { headerOverrides: { 'Accept-Language': 'en-US' } };

async function main() {
  const auth = await psn.exchangeAccessCodeForAuthTokens(await psn.exchangeNpssoForAccessCode(process.env.PSN_NPSSO));
  const accountId = (await psn.getProfileFromUserName(auth, TARGET)).profile.accountId;
  const { trophyTitles } = await psn.getUserTitles(auth, accountId, { limit: 800, ...LANG });
  for (const id of IDS) {
    const t = trophyTitles.find((x) => x.npCommunicationId === id);
    if (!t) { console.log(`${id}: нет в профиле`); continue; }
    const opt = { npServiceName: t.npServiceName, ...LANG };
    const groups = await psn.getTitleTrophyGroups(auth, id, opt);
    const gname = new Map(groups.trophyGroups.map((g) => [g.trophyGroupId, g.trophyGroupName.trim()]));
    const all = await psn.getTitleTrophies(auth, id, 'all', opt);
    const mine = await psn.getUserTrophiesEarnedForTitle(auth, accountId, id, 'all', opt);
    const earned = new Map(mine.trophies.map((x) => [x.trophyId, x]));
    const rows = all.trophies.map((x) => {
      const e = earned.get(x.trophyId) || {};
      return { id: x.trophyId, type: x.trophyType, group: gname.get(x.trophyGroupId) || x.trophyGroupId,
        name: x.trophyName.replace(/\s+/g, ' ').trim(), earnedAt: e.earnedDateTime || null,
        rarity: e.trophyEarnedRate ? Number(e.trophyEarnedRate) : null };
    }).sort((a, b) => String(a.earnedAt).localeCompare(String(b.earnedAt)));
    console.log(`=== ${id} ${t.trophyTitleName} (${t.trophyTitlePlatform}) lastUpdated=${t.lastUpdatedDateTime}`);
    for (const r of rows) console.log('DUMP\t' + [id, r.earnedAt, r.id, r.type, r.group, r.name, r.rarity].join('\t'));
  }
}
main().catch((e) => { console.error('Ошибка:', e.message); process.exit(1); });
