/* Neon Arcade — Crazy Eights (browser port).
   Mirrors arcade/games/crazyeights.py: same rules, same tuning tables. */

const CE_AI_STEP = { Beginner: 1.6, Mid: 1.1, Expert: 0.7 };
const CE_AI_SMART = { Beginner: 0.35, Mid: 0.65, Expert: 0.9 };

Arcade.register("crazyeights", {
  title: "Crazy Eights",
  icon: "8️⃣",
  color: "#ff78c8",
  tagline: "Match suit or rank, 8s are wild",
  help: "←→ pick · Enter play · P draw — or tap cards; 8s let you call a suit",

  start(canvas, ctx, input, api) {
    const W = canvas.width, H = canvas.height;
    const level = Arcade.normalizeLevel(api.difficulty);
    const sparks = new Arcade.Sparks();

    let deck, hand, aiHand, pile, suit, phase, timer, message;
    let cursor, passes, score, over, status;
    let suitBoxes = [];

    function reset() {
      deck = Cards.newDeck();
      hand = []; aiHand = [];
      for (let i = 0; i < 5; i++) { hand.push(deck.pop()); aiHand.push(deck.pop()); }
      pile = [deck.pop()];
      while (pile[0][0] === 8) {          // an opening 8 is awkward; redeal
        deck.unshift(pile.pop());
        for (let i = deck.length - 1; i > 0; i--) {
          const j = Math.floor(Math.random() * (i + 1));
          [deck[i], deck[j]] = [deck[j], deck[i]];
        }
        pile = [deck.pop()];
      }
      suit = pile[0][1];
      phase = "player"; timer = CE_AI_STEP[level];
      message = ""; cursor = 0; passes = 0;
      score = 0; over = false; status = "";
    }
    reset();

    // --- rules -------------------------------------------------------------
    const top = () => pile[pile.length - 1];
    const canPlay = c => c[0] === 8 || c[1] === suit || c[0] === top()[0];

    function drawUp(h) {                  // draw until something is playable
      while (deck.length && !h.some(canPlay)) h.push(deck.pop());
    }

    function bestSuit(h) {                // most common suit (8 heuristic)
      const counts = { S: 0, H: 0, D: 0, C: 0 };
      for (const [, s] of h) counts[s]++;
      return Object.keys(counts).reduce((a, b) =>
        counts[b] > counts[a] || (counts[b] === counts[a]
          && "SHDC".indexOf(b) < "SHDC".indexOf(a)) ? b : a);
    }

    function play(h, i, chosenSuit) {
      const card = h.splice(i, 1)[0];
      pile.push(card);
      suit = card[0] === 8 ? (chosenSuit || bestSuit(h)) : card[1];
      return card;
    }

    function handRects() {
      const n = hand.length;
      if (!n) return [];
      const step = Math.min(Cards.CARD_W + 8, 820 / n);
      const x0 = W / 2 - step * (n - 1) / 2 - Cards.CARD_W / 2;
      return hand.map((_, i) => ({ x: x0 + i * step, y: 470,
                                   w: Cards.CARD_W, h: Cards.CARD_H }));
    }

    function commitPlay(i, chosenSuit) {
      play(hand, i, chosenSuit);
      cursor = Math.min(cursor, Math.max(0, hand.length - 1));
      passes = 0; message = "";
      if (!hand.length) { win(); return; }
      phase = "ai"; timer = CE_AI_STEP[level];
      const rects = handRects();
      const spot = rects[Math.min(i, rects.length - 1)]
                 || { x: W / 2, y: 500 };
      sparks.burst(spot.x + Cards.CARD_W / 2, spot.y + Cards.CARD_H / 2,
                   "#ff78c8", 10, 220);
    }

    function tryPlayCursor() {
      if (cursor < 0 || cursor >= hand.length) return;
      if (canPlay(hand[cursor])) {
        if (hand[cursor][0] === 8) {
          phase = "choose"; message = "Choose a suit for your 8";
          return;
        }
        commitPlay(cursor);
      }
    }

    function pass() {
      if (deck.length) hand.push(deck.pop());
      cursor = Math.min(cursor, hand.length - 1);
      passes++;
      if (passes >= 2 && !deck.length) flipPile();
      phase = "ai"; timer = CE_AI_STEP[level];
    }

    function flipPile() {                 // nobody can play and the deck is dry
      const t = pile.pop();
      pile.reverse();
      pile.push(t);
      suit = top()[1];
      passes = 0; message = "Deck dry — pile flipped!";
    }

    function win() {
      const bonus = 50 + 5 * deck.length;
      score += bonus;
      over = true;
      status = `Hand emptied with ${deck.length} cards left — +${bonus}`
             + ` bonus, ${score} total.`;
      sparks.burst(W / 2, 300, "#ffcd46", 40, 380);
    }

    function aiTurn() {
      drawUp(aiHand);
      let playable = aiHand.map((c, i) => canPlay(c) ? i : -1)
                           .filter(i => i >= 0);
      if (!playable.length) {
        if (deck.length) {
          aiHand.push(deck.pop());
          playable = aiHand.map((c, i) => canPlay(c) ? i : -1)
                           .filter(i => i >= 0);
        }
        if (!playable.length && !deck.length) {
          flipPile();
          playable = aiHand.map((c, i) => canPlay(c) ? i : -1)
                           .filter(i => i >= 0);
        }
        if (!playable.length) return;    // AI passes too
      }
      // Smart AI dumps its highest non-8 card first; a rookie plays any.
      let pick;
      if (Math.random() < CE_AI_SMART[level]) {
        const eights = playable.filter(i => aiHand[i][0] === 8);
        const rest = playable.filter(i => aiHand[i][0] !== 8);
        pick = rest.length
          ? rest.reduce((a, b) => aiHand[b][0] > aiHand[a][0] ? b : a)
          : eights[0];
      } else {
        pick = playable[Math.floor(Math.random() * playable.length)];
      }
      const card = play(aiHand, pick);
      message = `AI played ${Cards.rankLabel(card[0])}${card[1]}`
              + (card[0] === 8 ? `, calls ${suit}` : "");
      if (!aiHand.length) {
        over = true;
        status = `The AI emptied its hand first — you scored ${score}.`;
        return;
      }
      phase = "player";
      cursor = Math.max(0, Math.min(cursor, hand.length - 1));
    }

    // Demo bot: dumps its highest playable card (saving 8s for later),
    // calls its strongest suit on a wild eight, draws when stuck (mirrors
    // crazyeights.py demo_update).
    let react = 0;
    function demoBot(dt) {
      if (over) return;
      if (phase === "choose") {                   // call the strongest suit
        const s = bestSuit(hand);
        input.tapped.push("Digit" + ("SHDC".indexOf(s) + 1));
        return;
      }
      if (phase !== "player") return;
      react -= dt;
      if (react > 0) return;
      react = 0.3 + Math.random() * 0.3;
      const playable = hand.map((c, i) => canPlay(c) ? i : -1)
                           .filter(i => i >= 0);
      if (playable.length) {
        const rest = playable.filter(i => hand[i][0] !== 8);
        let pick = playable[0];
        for (const i of rest) if (hand[i][0] > hand[pick][0]) pick = i;
        cursor = pick;
        input.tapped.push("Enter");
      } else {
        input.tapped.push("KeyP");                // nothing playable: draw
      }
    }

    // --- loop ----------------------------------------------------------------
    const loop = Arcade.createLoop(dt => {
      if (over) { sparks.update(dt); return; }
      if (api.demo) demoBot(dt);
      if (phase === "ai") {
        timer -= dt;
        if (timer <= 0) aiTurn();
      }
      for (const c of input.drainClicks()) {
        if (phase === "choose") {
          for (const [s, box] of suitBoxes) {
            if (c.x >= box.x && c.x <= box.x + box.w
                && c.y >= box.y && c.y <= box.y + box.h) commitPlay(cursor, s);
          }
        } else if (phase === "player") {
          const rects = handRects();
          for (let i = 0; i < rects.length; i++) {
            const r = rects[i];
            if (c.x >= r.x && c.x <= r.x + r.w && c.y >= r.y
                && c.y <= r.y + r.h) { cursor = i; tryPlayCursor(); break; }
          }
        }
      }
      for (const k of input.drainTaps()) {
        if (phase === "choose") {
          const idx = ["Digit1", "Digit2", "Digit3", "Digit4"].indexOf(k);
          if (idx >= 0) commitPlay(cursor, "SHDC"[idx]);
        } else if (phase === "player") {
          if (k === "ArrowLeft" || k === "KeyA")
            cursor = Math.max(0, cursor - 1);
          else if (k === "ArrowRight" || k === "KeyD")
            cursor = Math.min(hand.length - 1, cursor + 1);
          else if (k === "Enter" || k === "Space" || k === "NumpadEnter")
            tryPlayCursor();
          else if (k === "KeyP") pass();
        }
      }
      sparks.update(dt);
      if (over) api.gameOver(status, score);
    }, draw);

    // --- render ---------------------------------------------------------------
    function draw() {
      const grad = ctx.createLinearGradient(0, 0, 0, H);
      grad.addColorStop(0, "#28102c"); grad.addColorStop(1, "#160a1e");
      ctx.fillStyle = grad; ctx.fillRect(0, 0, W, H);

      Arcade.text(ctx, `SCORE ${score}`, 110, 26, 26, "#fff", "left", true);
      Arcade.text(ctx, `SUIT ${suit}   DECK ${deck.length}`, W - 130, 56, 18,
                  "#e6bedc");
      Arcade.text(ctx, `AI HAND  ${aiHand.length}`, 110, 56, 18, "#e6bedc",
                  "left");

      // AI's face-down fan.
      {
        const n = aiHand.length;
        const step = Math.min(Cards.CARD_W + 8, 500 / Math.max(1, n));
        const x0 = W / 2 - step * (n - 1) / 2 - Cards.CARD_W / 2;
        for (let i = 0; i < n; i++)
          Cards.drawCard(ctx, x0 + i * step, 96, Cards.CARD_W, Cards.CARD_H,
                         null, true);
      }

      // Discard pile + active suit badge.
      const px = W / 2 - Cards.CARD_W / 2, py = 280 - Cards.CARD_H / 2;
      Cards.drawCard(ctx, px, py, Cards.CARD_W, Cards.CARD_H, top(), false);
      const bx = px + Cards.CARD_W - 6, by = py - 14;
      ctx.fillStyle = "#140c1a";
      ctx.beginPath(); ctx.arc(bx + 20, by + 20, 20, 0, Math.PI * 2); ctx.fill();
      Cards.drawSuit(ctx, suit, bx + 20, by + 20, 13,
                     (suit === "H" || suit === "D") ? Cards.RED : "#96a0ff");

      if (message) Arcade.text(ctx, message, W / 2, 372, 20, "#ffdcf0");
      else if (phase === "player") {
        const any = hand.some(canPlay);
        Arcade.text(ctx, any ? "Pick a card — playable ones glow"
                             : "Nothing playable — press P to draw",
                    W / 2, 372, 18, "#c8aac8");
      }

      // Player's hand: playable glow + cursor frame.
      const rects = handRects();
      for (let i = 0; i < hand.length; i++) {
        const r = rects[i];
        Cards.drawCard(ctx, r.x, r.y, r.w, r.h, hand[i], false);
        if (canPlay(hand[i])) {
          ctx.strokeStyle = "#8cffaa"; ctx.lineWidth = 2;
          Arcade.roundRect(ctx, r.x + 1, r.y + 1, r.w - 2, r.h - 2, 9);
          ctx.stroke();
        }
        if (i === cursor && phase === "player") {
          ctx.strokeStyle = "#ffcd46"; ctx.lineWidth = 3;
          Arcade.roundRect(ctx, r.x - 4, r.y - 4, r.w + 8, r.h + 8, 12);
          ctx.stroke();
        }
      }

      // Suit-choose overlay.
      suitBoxes = [];
      if (phase === "choose") {
        ctx.fillStyle = "rgba(10,6,18,0.78)"; ctx.fillRect(0, 0, W, H);
        Arcade.text(ctx, "CHOOSE YOUR SUIT", W / 2, 220, 28, "#ffcd46",
                    "center", true);
        ["S", "H", "D", "C"].forEach((s, k) => {
          const cx = W / 2 - 135 + k * 90;
          const box = { x: cx - 32, y: 260, w: 64, h: 64 };
          suitBoxes.push([s, box]);
          const col = (s === "H" || s === "D") ? Cards.RED : "#96a0ff";
          Arcade.fillRoundRect(ctx, box.x, box.y, box.w, box.h, 12, "#1e1428");
          ctx.strokeStyle = col; ctx.lineWidth = 2;
          Arcade.roundRect(ctx, box.x + 1, box.y + 1, box.w - 2,
                                         box.h - 2, 11);
          ctx.stroke();
          Cards.drawSuit(ctx, s, cx, 292, 20, col);
        });
        Arcade.text(ctx, "keys 1-4 or click", W / 2, 356, 16, "#c8aac8");
      }

      Arcade.text(ctx, "←→ pick · Enter play · P draw", W / 2, H - 26, 16,
                  "#bea0be");
      sparks.draw(ctx);
      Arcade.speedBadge(ctx, level, W - 18, 26, "right");
    }

    return loop;
  },
});