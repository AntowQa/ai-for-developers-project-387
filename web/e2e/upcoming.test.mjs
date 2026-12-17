import assert from "node:assert/strict";
import { test } from "node:test";
import { chromium } from "playwright";

test("владелец видит подтверждённые встречи до окончания и ищет их по имени или email", async (t) => {
  const browser = await chromium.launch();
  const context = await browser.newContext({
    baseURL: process.env.BOOKING_BASE_URL,
    timezoneId: "America/Los_Angeles",
  });
  context.setDefaultTimeout(5000);
  const evidence = process.env.EVIDENCE_DIR;
  if (evidence) await context.tracing.start({ screenshots: true, snapshots: true });
  t.after(async () => {
    try {
      if (evidence) await context.tracing.stop({ path: `${evidence}/upcoming.zip` });
    } finally {
      await browser.close();
    }
  });
  const page = await context.newPage();

  for (const [time, name, email, comment] of [
    ["12:30", "Vera Lee", "lee@example.net"],
    ["12:00", "Юрий ΚΩΣΤΑΣ", "yuri@example.net"],
    ["11:30", "Вера", "vera@example.org", "Вопрос о расписании"],
  ]) {
    await page.goto("/booking");
    await page.getByRole("button", { name: "Консультация", exact: true }).click();
    await page.getByRole("button", { name: /^10 декабря/ }).click();
    await page.getByRole("button", { name: time, exact: true }).click();
    await page.getByLabel("Имя", { exact: true }).fill(name);
    await page.getByLabel("Email", { exact: true }).fill(email);
    if (comment) await page.getByLabel("Комментарий").fill(comment);
    await page.getByRole("button", { name: "Подтвердить" }).click();
    await page.getByRole("heading", { name: "Запись подтверждена" }).waitFor();
  }
  await page.getByText("Консультация", { exact: true }).waitFor();
  const meetingTime = /10 декабря 2026.*11:30–12:00.*Europe\/Moscow/;
  await page.getByText(meetingTime).waitFor();

  const listOpened = new Date("2026-12-07T07:10:00Z");
  await page.clock.install({ time: new Date("2026-12-07T07:09:00Z") });
  await page.clock.pauseAt(listOpened);
  await page.goto("/owner");
  await page.getByRole("link", { name: "Предстоящие встречи" }).click();
  const booking = page.getByRole("listitem").filter({ hasText: "vera@example.org" });
  await booking.getByRole("heading", { name: "Консультация", exact: true }).waitFor();
  await booking.getByText(meetingTime).waitFor();
  await booking.getByText("Вера", { exact: true }).waitFor();
  await booking.getByText("vera@example.org", { exact: true }).waitFor();
  await booking.getByText("Вопрос о расписании", { exact: true }).waitFor();

  const unfiltered = await context.newPage();
  await unfiltered.goto(page.url());
  await unfiltered.getByText("lee@example.net", { exact: true }).waitFor();

  const endsAt = new Date("2026-12-10T09:00:00Z");
  await page.clock.fastForward(endsAt.getTime() - listOpened.getTime() - 1);
  await booking.waitFor({ state: "visible" });
  const emails = page.getByRole("listitem").getByText(/@/);
  const allGuests = ["vera@example.org", "yuri@example.net", "lee@example.net"];
  assert.deepEqual(await emails.allTextContents(), allGuests);
  const foundCount = page.getByText(/^Найдено: \d+ из \d+$/);
  const searchStatus = page.getByRole("status");
  const assertFoundCount = async (text) => {
    await foundCount.waitFor();
    assert.equal(await foundCount.textContent(), text);
    assert.equal(await searchStatus.count(), 1);
    assert.equal(await searchStatus.textContent(), text);
  };
  const assertStatusCleared = async () => {
    assert.equal(await foundCount.count(), 0);
    assert.equal(await searchStatus.count(), 1);
    assert.equal(await searchStatus.textContent(), "");
  };

  assert.equal(await foundCount.count(), 0);
  assert.equal(await searchStatus.count(), 1);
  assert.equal(await searchStatus.textContent(), "");
  const search = page.getByRole("searchbox", { name: "Поиск по имени или email" });
  await search.fill("ΚΩΣ");
  assert.deepEqual(await emails.allTextContents(), ["yuri@example.net"]);
  await assertFoundCount("Найдено: 1 из 3");
  await search.fill(".*");
  assert.deepEqual(await emails.allTextContents(), []);
  await assertFoundCount("Найдено: 0 из 3");
  await search.fill("  еР  ");
  assert.deepEqual(await emails.allTextContents(), ["vera@example.org"]);
  await assertFoundCount("Найдено: 1 из 3");
  await search.fill("   ");
  assert.deepEqual(await emails.allTextContents(), allGuests);
  await assertStatusCleared();
  await search.fill("@EXAMPLE.n");
  if (evidence) await page.screenshot({ path: `${evidence}/search.png`, fullPage: true });
  assert.deepEqual(await emails.allTextContents(), ["yuri@example.net", "lee@example.net"]);
  await assertFoundCount("Найдено: 2 из 3");
  await search.fill("eRA");
  assert.deepEqual(await emails.allTextContents(), ["vera@example.org", "lee@example.net"]);
  await assertFoundCount("Найдено: 2 из 3");
  await search.fill("");
  assert.deepEqual(await emails.allTextContents(), allGuests);
  await assertStatusCleared();

  const noMatches = page.getByText("Ничего не найдено", { exact: true });
  const reset = page.getByRole("button", { name: "Сбросить поиск" });
  const empty = "Пока нет предстоящих встреч.";
  await search.fill("расписании");
  await noMatches.waitFor();
  await assertFoundCount("Найдено: 0 из 3");
  assert.equal(await page.getByRole("list").count(), 0);
  assert.equal(await page.getByText(empty).count(), 0);
  await reset.click();
  assert.equal(await search.inputValue(), "");
  assert.deepEqual(await emails.allTextContents(), allGuests);
  await assertStatusCleared();

  await search.fill("Юрий");
  assert.deepEqual(await emails.allTextContents(), ["yuri@example.net"]);
  await assertFoundCount("Найдено: 1 из 3");
  const yuriCard = page.getByRole("listitem").filter({ hasText: "yuri@example.net" });
  await yuriCard.getByRole("heading", { name: "Консультация", exact: true }).waitFor();
  await yuriCard.getByText("Юрий ΚΩΣΤΑΣ", { exact: true }).waitFor();

  await page.clock.fastForward(1);
  await booking.waitFor({ state: "detached" });
  assert.equal(await search.inputValue(), "Юрий");
  assert.deepEqual(await emails.allTextContents(), ["yuri@example.net"]);
  await yuriCard.getByRole("heading", { name: "Консультация", exact: true }).waitFor();
  await yuriCard.getByText("Юрий ΚΩΣΤΑΣ", { exact: true }).waitFor();
  await assertFoundCount("Найдено: 1 из 2");

  await search.fill("");
  assert.deepEqual(await emails.allTextContents(), ["yuri@example.net", "lee@example.net"]);
  await assertStatusCleared();

  await search.fill("Юрий");
  assert.deepEqual(await emails.allTextContents(), ["yuri@example.net"]);
  await assertFoundCount("Найдено: 1 из 2");
  await page.clock.fastForward(30 * 60 * 1000);
  await noMatches.waitFor();
  await assertFoundCount("Найдено: 0 из 1");
  assert.equal(await search.inputValue(), "Юрий");
  assert.equal(await page.getByRole("list").count(), 0);
  await reset.click();
  assert.equal(await search.inputValue(), "");
  assert.deepEqual(await emails.allTextContents(), ["lee@example.net"]);
  await assertStatusCleared();

  await search.fill("lee");
  assert.deepEqual(await emails.allTextContents(), ["lee@example.net"]);
  await assertFoundCount("Найдено: 1 из 1");
  await unfiltered.getByText("lee@example.net", { exact: true }).waitFor();
  await page.clock.fastForward(30 * 60 * 1000);
  await page.getByText(empty, { exact: true }).waitFor();
  await unfiltered.getByText(empty, { exact: true }).waitFor();
  assert.equal(await foundCount.count(), 0);
  assert.equal(await searchStatus.count(), 0);
  assert.equal(await noMatches.count(), 0);
  assert.equal(await reset.count(), 0);
  assert.equal(await search.count(), 0);
});
