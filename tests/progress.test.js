// Tests for the reader's progress module, through its interface only.
// run: node --test tests/
const test = require("node:test");
const assert = require("node:assert/strict");
const { createProgress } = require("../site/progress.js");

function setup(saved) {
  const storage = { v: saved === undefined ? null : JSON.stringify(saved), get() { return this.v; }, set(x) { this.v = x; }, remove() { this.v = null; } };
  const time = { now: new Date(2026, 11, 3, 12, 0, 0) };
  const clock = () => new Date(time.now.getTime());
  const open = () => createProgress(storage, clock, { lang: "en" });
  const days = n => { time.now = new Date(time.now.getTime() + n * 864e5); };
  return { storage, time, open, days, p: open() };
}
const anyCard = () => true;

test("a first read starts a streak of one and counts toward today", () => {
  const { p } = setup();
  const r = p.markRead("v01");
  assert.equal(r.counted, true);
  assert.equal(p.countToday(), 1);
  assert.equal(p.streakNow(), 1);
  assert.equal(p.state.total, 1);
});

test("reading the same card again does not count twice", () => {
  const { p } = setup();
  p.markRead("v01");
  assert.equal(p.markRead("v01").counted, false);
  assert.equal(p.countToday(), 1);
});

test("a read on the following day extends the streak and restarts the daily count", () => {
  const { p, days } = setup();
  p.markRead("v01");
  days(1);
  assert.equal(p.countToday(), 0);
  assert.equal(p.streakNow(), 1, "yesterday's streak is still alive before today's first read");
  p.markRead("v02");
  assert.equal(p.streakNow(), 2);
  assert.equal(p.countToday(), 1);
});

test("a skipped day ends the streak", () => {
  const { p, days } = setup();
  p.markRead("v01");
  days(2);
  assert.equal(p.streakNow(), 0);
  p.markRead("v02");
  assert.equal(p.streakNow(), 1);
});

test("a session left open past midnight counts the next read on the new day", () => {
  const { p, time } = setup();
  time.now = new Date(2026, 11, 3, 23, 50, 0);
  p.markRead("v01");
  time.now = new Date(2026, 11, 4, 0, 10, 0);          // same page, never reloaded
  p.markRead("v02");
  assert.equal(p.state.last, "2026-12-04");
  assert.equal(p.countToday(), 1);
  assert.equal(p.streakNow(), 2);
});

test("the goal is signalled on the read that reaches it, and only on that one", () => {
  const { p } = setup();
  p.set({ goal: 3 });
  assert.equal(p.markRead("v01").goalReached, false);
  assert.equal(p.markRead("v02").goalReached, false);
  assert.equal(p.markRead("v03").goalReached, true);
  assert.equal(p.markRead("v04").goalReached, false);
});

test("a kept card comes back after 7 days and again after 30", () => {
  const { p, days } = setup();
  p.toggleH("a01");
  days(6);
  assert.deepEqual(p.dueReviews(anyCard), []);
  days(1);
  assert.deepEqual(p.dueReviews(anyCard), [{ id: "a01", stage: "d7", age: 7, done: false, why: "h" }]);
  assert.equal(p.markReview("a01", "d7").counted, true);
  assert.equal(p.dueReviews(anyCard)[0].done, true, "a review done today stays visible as done");
  assert.equal(p.countToday(), 1, "a review counts toward the daily goal");
  days(1);
  assert.deepEqual(p.dueReviews(anyCard), []);
  days(22);
  assert.deepEqual(p.dueReviews(anyCard).map(x => x.stage), ["d30"]);
});

test("a review is counted once", () => {
  const { p, days } = setup();
  p.toggleH("a01");
  days(7);
  p.markReview("a01", "d7");
  assert.equal(p.markReview("a01", "d7").counted, false);
  assert.equal(p.state.rvDone, 1);
});

test("at most two reviews are offered per day, the oldest first", () => {
  const { p, days } = setup();
  p.toggleH("a01");
  days(1); p.saveTo("v01", "s1");
  days(1); p.toggleH("m01");
  days(10);
  assert.deepEqual(p.dueReviews(anyCard).map(x => x.id), ["a01", "v01"]);
  assert.equal(p.dueReviews(anyCard)[1].why, "saved");
});

test("a card that left the library is not offered for review", () => {
  const { p, days } = setup();
  p.toggleH("a01");
  days(7);
  assert.deepEqual(p.dueReviews(id => id !== "a01"), []);
});

test("the review clock starts at the first keep and does not restart", () => {
  const { p, days } = setup();
  p.toggleH("a01");
  days(3);
  p.saveTo("a01", "s1");
  assert.equal(p.state.marks.a01, "2026-12-03");
});

test("agreeing twice withdraws the H signal", () => {
  const { p } = setup();
  assert.equal(p.toggleH("a01"), true);
  assert.equal(p.toggleH("a01"), false);
  assert.deepEqual(p.state.h, []);
});

test("a card can be saved to a new stash and removed again", () => {
  const { p } = setup();
  const stash = p.addStash("Board prep");
  p.saveTo("v01", stash.id);
  assert.equal(p.state.saved.v01, stash.id);
  p.unsave("v01");
  assert.equal(p.state.saved.v01, undefined);
});

test("progress is still there after the page is opened again", () => {
  const { p, open } = setup();
  p.markRead("v01");
  p.toggleH("v01");
  const again = open();
  assert.equal(again.countToday(), 1);
  assert.deepEqual(again.state.h, ["v01"]);
});

test("reset clears progress but keeps language and look", () => {
  const { p } = setup();
  p.set({ lang: "it", skin: "silver" });
  p.markRead("v01");
  p.reset();
  assert.equal(p.state.total, 0);
  assert.deepEqual(p.state.read, []);
  assert.equal(p.state.lang, "it");
  assert.equal(p.state.skin, "silver");
  assert.equal(p.state.onb, true);
});

test("state saved by an older version loads: likes become H, wing filters become wing ids", () => {
  const { p } = setup({ likes: ["v01"], filter: "ancients", lang: "es", streak: 3 });
  assert.deepEqual(p.state.h, ["v01"]);
  assert.equal(p.state.filter, "a");
  assert.equal(p.state.lang, "es");
  assert.equal(p.state.goal, 5, "fields the old state lacks take their defaults");
});

test("a first visit takes the language the page proposes", () => {
  const { p } = setup();
  assert.equal(p.state.lang, "en");
});

test("unreadable storage does not stop the page: progress starts empty", () => {
  const storage = { get() { throw new Error("blocked"); }, set() { throw new Error("blocked"); }, remove() {} };
  const p = createProgress(storage, () => new Date(2026, 11, 3, 12, 0, 0), { lang: "en" });
  assert.equal(p.markRead("v01").counted, true);
  assert.equal(p.countToday(), 1);
});
