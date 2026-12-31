/* Neon Arcade — Blackjack (browser port).
   Mirrors arcade/games/blackjack.py: same rules, same tuning tables. */

const BJ_BET = 10;
const BJ_DEAL_STEP = 0.26, BJ_DEALER_STEP = 0.5;
// Per-level tuning: a smaller starting bankroll is harder to survive, and
// Expert dealers hit soft 17 (the classic casino rule that tightens play).
const BJ_BANKROLL = { Beginner: 150, Mid: 100, Expert: 70 };
const BJ_HIT_SOFT_17 = { Beginner: false, Mid: false, Expert: true };

// Best total for *cards*; returns [total, isSoft]. Aces count as 1 first,
// then one ace upgrades to 11 whenever that still fits under 21.
function bjHandValue(cards) {
  let total = 0, aces = 0;
  for (const [r] of cards) {
    total += r === 14 ? 1 : r >= 10 ? 10 : r;
    if (r === 14) aces++;
  }
  let soft = false;
  if (aces && total + 10 <= 21) { total += 10; soft = true; }
  return [total, soft];
}

Arcade.register("blackjack", {
  title: "Blackjack",
  icon: "🂡",
  color: "#ffcd46",
  tagline: "Hit 21 before the dealer",
  help: "H hit · S stand · D double (first two cards) — or tap the buttons",

  start(canvas, ctx, input, api) {
    const W = canvas.width, H = canvas.height;
    const level = Arcade.normalizeLevel(api.difficulty);
    const sparks = new Arcade.Sparks();

    let deck, bank, player, dealer, phase, timer, dealI, hidden;
    let message, handNo, score, over, status;

    function startHand() {
      handNo++;
      if (deck.length < 15) deck = Cards.newDeck();
      bank -= BJ_BET;
      player = []; dealer = [];
      hidden = true; phase = "deal"; timer = 0.4; dealI = 0; message = "";
    }

    function reset() {
      deck = Cards.newDeck();
      bank = BJ_BANKROLL[level];
      player = []; dealer = [];
      score = 0; over = false; status = ""; handNo = 0;
      startHand();
    }
    reset();

    // --- rules -------------------------------------------------------------
    function resolve(kind, msg) {
      hidden = false; message = msg; phase = "result";
      if (kind === "win" || kind === "blackjack") {
        const profit = kind === "blackjack" ? 15 : BJ_BET;
        bank += BJ_BET + profit;                  // stake back + winnings
        score += profit;
        sparks.burst(W / 2, 372, "#ffcd46", 22, 300);
      } else if (kind === "push") {
        bank += BJ_BET;
      }
      if (bank < BJ_BET) {                        // can't cover the next bet
        over = true;
        status = `Out of chips after ${handNo} hands — ${score} chips won.`;
      }
    }

    function naturals() {
      const [pv] = bjHandValue(player), [dv] = bjHandValue(dealer);
      if (pv === 21 || dv === 21) {
        if (pv === 21 && dv === 21) resolve("push", "Both have blackjack — push.");
        else if (pv === 21) resolve("blackjack", "Blackjack! Pays 3 to 2.");
        else resolve("lose", "Dealer has blackjack.");
      } else phase = "player";
    }

    function hit() {
      if (phase !== "player") return;
      player.push(deck.pop());
      const [v] = bjHandValue(player);
      if (v > 21) resolve("lose", `Bust with ${v}!`);
      else if (v === 21) stand();
    }

    function stand() {
      if (phase !== "player") return;
      hidden = false; phase = "dealer"; timer = BJ_DEALER_STEP * 0.6;
    }

    function doubleDown() {
      if (phase !== "player" || player.length !== 2 || bank < 2 * BJ_BET)
        return;
      bank -= BJ_BET;
      player.push(deck.pop());
      const [v] = bjHandValue(player);
      if (v > 21) resolve("lose", `Bust with ${v} after doubling!`);
      else { hidden = false; phase = "dealer"; timer = BJ_DEALER_STEP * 0.6; }
    }

    function dealerTurn() {
      const [v, soft] = bjHandValue(dealer);
      if (v < 17 || (BJ_HIT_SOFT_17[level] && v === 17 && soft)) {
        dealer.push(deck.pop());
        timer = BJ_DEALER_STEP;
        return;
      }
      const [pv] = bjHandValue(player);
      if (v > 21) resolve("win", `Dealer busts with ${v} — you win!`);
      else if (pv > v) resolve("win", `${pv} beats ${v} — you win!`);
      else if (pv < v) resolve("lose", `Dealer's ${v} beats your ${pv}.`);
      else resolve("push", `Push at ${pv}.`);
    }

    // --- buttons (canvas-space hit targets) ---------------------------------
    function buttons() {
      const out = [];
      if (phase === "player") {
        const dblOk = player.length === 2 && bank >= 2 * BJ_BET;
        const bw = 132, gap = 20;
        let x = W / 2 - (bw * 3 + gap * 2) / 2;
        for (const [label, ok, fn] of [["HIT", true, hit],
                                       ["STAND", true, stand],
                                       ["DOUBLE", dblOk, doubleDown]]) {
          out.push({ label, x, y: 502, w: bw, h: 44, ok, fn });
          x += bw + gap;
        }
      } else if (phase === "result" && !over) {
        out.push({ label: "DEAL NEXT", x: W / 2 - 100, y: 502, w: 200, h: 44,
                   ok: true, fn: startHand });
      }
      return out;
    }

    // Demo bot: tidy basic strategy — double 11s, stand on stiff totals
    // against bust-prone dealers, hit everything else up to 17; deal the
    // next hand promptly (mirrors blackjack.py demo_update).
    let react = 0;
    function demoBot(dt) {
      if (over) return;
      if (phase === "player") {
        react -= dt;
        if (react > 0) return;
        react = 0.35 + Math.random() * 0.35;
        const [pv, soft] = bjHandValue(player);
        const up = dealer.length ? dealer[0][0] : 10;   // dealer's up-card
        const upv = up === 14 ? 11 : Math.min(up, 10);
        if (pv === 11 && player.length === 2 && bank >= 2 * BJ_BET)
          input.tapped.push("KeyD");
        else if (pv >= 17 || (!soft && pv >= 12 && pv <= 16 && upv <= 6))
          input.tapped.push("KeyS");
        else
          input.tapped.push("KeyH");
      } else if (phase === "result") {
        input.tapped.push("Space");               // deal the next hand
      }
    }

    const loop = Arcade.createLoop(dt => {
      if (over) { sparks.update(dt); return; }
      if (api.demo) demoBot(dt);
      if (phase === "deal") {
        timer -= dt;
        if (timer <= 0) {
          (dealI % 2 === 0 ? player : dealer).push(deck.pop());
          dealI++; timer = BJ_DEAL_STEP;
          if (dealI === 4) naturals();
        }
      } else if (phase === "dealer") {
        timer -= dt;
        if (timer <= 0) dealerTurn();
      }
      for (const c of input.drainClicks()) {
        for (const b of buttons()) {
          if (b.ok && c.x >= b.x && c.x <= b.x + b.w
              && c.y >= b.y && c.y <= b.y + b.h) b.fn();
        }
      }
      for (const k of input.drainTaps()) {
        if (phase === "player") {
          if (k === "KeyH") hit();
          else if (k === "KeyS") stand();
          else if (k === "KeyD") doubleDown();
        } else if (phase === "result"
                   && (k === "Enter" || k === "Space" || k === "NumpadEnter")) {
          startHand();
        }
      }
      sparks.update(dt);
      if (over) api.gameOver(status, score);
    }, draw);

    // --- render --------------------------------------------------------------
    function handRow(cards, topY) {
      const n = cards.length;
      if (!n) return;
      const step = Math.min(Cards.CARD_W + 10, 780 / n);
      const x0 = W / 2 - step * (n - 1) / 2 - Cards.CARD_W / 2;
      for (let i = 0; i < n; i++) {
        Cards.drawCard(ctx, x0 + i * step, topY, Cards.CARD_W, Cards.CARD_H,
                       cards[i], hidden && i === 1);   // hole card = 2nd dealt
      }
    }

    function draw() {
      const grad = ctx.createLinearGradient(0, 0, 0, H);
      grad.addColorStop(0, "#10281f"); grad.addColorStop(1, "#091814");
      ctx.fillStyle = grad; ctx.fillRect(0, 0, W, H);

      Arcade.text(ctx, `BANK ${bank}`, 120, 26, 26, "#ffcd46", "left", true);
      Arcade.text(ctx, `WON ${score}  ·  HAND ${handNo}`, 128, 56, 18,
                  "#aac8b9", "left");

      const [dv] = dealer.length ? bjHandValue(dealer) : [0];
      Arcade.text(ctx, hidden ? "DEALER" : `DEALER  ${dv}`, W / 2, 88, 22,
                  "#dcebe4", "center", true);
      handRow(dealer, 108);

      const [pv] = player.length ? bjHandValue(player) : [0];
      Arcade.text(ctx, `YOU  ${pv}` + (pv > 21 ? "  BUST" : ""), W / 2, 296,
                  22, "#dcebe4", "center", true);
      handRow(player, 316);

      if (message) Arcade.text(ctx, message, W / 2, 462, 24, "#fff0c8");

      for (const b of buttons()) {
        Arcade.fillRoundRect(ctx, b.x, b.y, b.w, b.h, 12,
                             b.ok ? "#3a785c" : "#283430");
        ctx.strokeStyle = b.ok ? "#ffcd46" : "#5a6460"; ctx.lineWidth = 2;
        Arcade.roundRect(ctx, b.x + 1, b.y + 1, b.w - 2, b.h - 2, 11);
        ctx.stroke();
        Arcade.text(ctx, b.label, b.x + b.w / 2, b.y + b.h / 2 + 1, 20,
                    b.ok ? "#0c1a14" : "#828c88", "center", true);
      }

      Arcade.text(ctx, "H hit · S stand · D double (first two cards)",
                  W / 2, H - 26, 16, "#8caa9b");
      sparks.draw(ctx);
      Arcade.speedBadge(ctx, level, W - 18, 26, "right");
    }

    return loop;
  },
});