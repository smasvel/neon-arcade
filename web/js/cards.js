/* Neon Arcade — shared card deck + neon card art for the browser trio.
   Mirrors arcade/cards.py: same suits, same colours, same vector glyphs
   (the bundled font has no ♠♥♦♣ shapes, so suits are drawn as paths). */

const Cards = (() => {
  const SUITS = ["S", "H", "D", "C"];
  const RANKS = [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14];
  const CARD_W = 72, CARD_H = 104;
  const RED = "#ec3e60", BLACK = "#3a4280";

  function newDeck() {
    const deck = [];
    for (const s of SUITS) for (const r of RANKS) deck.push([r, s]);
    for (let i = deck.length - 1; i > 0; i--) {      // Fisher-Yates shuffle
      const j = Math.floor(Math.random() * (i + 1));
      [deck[i], deck[j]] = [deck[j], deck[i]];
    }
    return deck;
  }

  function rankLabel(r) {
    return r === 14 ? "A" : r === 13 ? "K" : r === 12 ? "Q"
         : r === 11 ? "J" : String(r);
  }

  function suitColor(s) { return s === "H" || s === "D" ? RED : BLACK; }

  // One vector suit glyph centred at (x, y), roughly `size` px tall.
  function drawSuit(ctx, suit, x, y, size, color) {
    ctx.save();
    ctx.translate(x, y);
    const s = size / 10;                        // work in tenths of `size`
    ctx.fillStyle = color;
    ctx.beginPath();
    if (suit === "H") {
      ctx.moveTo(0, 4 * s);
      ctx.bezierCurveTo(-9 * s, -2 * s, -5 * s, -8 * s, 0, -3.5 * s);
      ctx.bezierCurveTo(5 * s, -8 * s, 9 * s, -2 * s, 0, 4 * s);
    } else if (suit === "D") {
      ctx.moveTo(0, -6 * s); ctx.lineTo(4.5 * s, 0);
      ctx.lineTo(0, 6 * s); ctx.lineTo(-4.5 * s, 0);
    } else if (suit === "S") {
      ctx.moveTo(0, -6 * s);
      ctx.bezierCurveTo(7 * s, -1 * s, 6 * s, 3.5 * s, 1.2 * s, 3.2 * s);
      ctx.lineTo(2.4 * s, 6 * s); ctx.lineTo(-2.4 * s, 6 * s);
      ctx.lineTo(-1.2 * s, 3.2 * s);
      ctx.bezierCurveTo(-6 * s, 3.5 * s, -7 * s, -1 * s, 0, -6 * s);
    } else {                                        // club: three lobes + stem
      const r = 2.6 * s;
      ctx.arc(0, -3 * s, r, 0, Math.PI * 2);
      ctx.moveTo(-2.9 * s + r, 1.4 * s);
      ctx.arc(-2.9 * s, 1.4 * s, r, 0, Math.PI * 2);
      ctx.moveTo(2.9 * s + r, 1.4 * s);
      ctx.arc(2.9 * s, 1.4 * s, r, 0, Math.PI * 2);
      ctx.moveTo(1.4 * s, 6 * s);
      ctx.quadraticCurveTo(0.6 * s, 3 * s, 0, 2 * s);
      ctx.quadraticCurveTo(-0.6 * s, 3 * s, -1.4 * s, 6 * s);
    }
    ctx.fill();
    ctx.restore();
  }

  // One neon card into rect (x, y, w, h). card = [rank, suit] or null;
  // faceDown draws the patterned back. All detail scales with the rect.
  function drawCard(ctx, x, y, w, h, card, faceDown) {
    const radius = Math.max(4, w / 8);
    ctx.save();
    if (faceDown) {
      ctx.fillStyle = "#1c183e";
      ctx.strokeStyle = "#7a5ce0"; ctx.lineWidth = Math.max(2, w / 36);
      roundPath(ctx, x, y, w, h, radius); ctx.fill(); ctx.stroke();
      ctx.strokeStyle = "#46388c"; ctx.lineWidth = 1;
      roundPath(ctx, x + w / 8, y + h / 12, w * 0.75, h * 0.83,
                Math.max(3, radius - 3));
      ctx.stroke();
      drawSuit(ctx, "S", x + w / 2, y + h / 2, Math.min(w, h) * 0.16,
               "#7a5ce0");
      ctx.restore();
      return;
    }
    const col = card ? suitColor(card[1]) : "#7878a0";
    ctx.fillStyle = "#f4f4fc"; ctx.strokeStyle = col;
    ctx.lineWidth = Math.max(2, w / 36);
    roundPath(ctx, x, y, w, h, radius); ctx.fill(); ctx.stroke();
    if (!card) { ctx.restore(); return; }

    const [rank, suit] = card;
    const pad = Math.max(4, w * 0.1);
    const fs = Math.max(12, h * 0.21);
    ctx.fillStyle = col;
    ctx.font = `bold ${fs}px "Trebuchet MS", sans-serif`;
    ctx.textAlign = "left"; ctx.textBaseline = "top";
    const label = rankLabel(rank);
    ctx.fillText(label, x + pad, y + pad / 2);
    const lw = ctx.measureText(label).width;
    const lh = fs * 1.15;
    const small = Math.max(3, h * 0.07), gap = Math.max(2, h * 0.05);
    drawSuit(ctx, suit, x + pad + lw / 2,
             y + pad / 2 + lh + gap + small, small, col);
    drawSuit(ctx, suit, x + w / 2, y + h / 2 + h / 16,
             Math.min(w, h) * 0.21, col);
    // Mirrored corner, bottom-right.
    ctx.save();
    ctx.translate(x + w - pad - lw / 2, y + h - pad / 2 - lh / 2);
    ctx.rotate(Math.PI);
    ctx.textAlign = "center"; ctx.textBaseline = "middle";
    ctx.fillText(label, 0, 0);
    ctx.restore();
    drawSuit(ctx, suit, x + w - pad - lw / 2,
             y + h - pad / 2 - lh - gap - small, small, col);
    ctx.restore();
  }

  function roundPath(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }

  return { SUITS, RANKS, CARD_W, CARD_H, RED, BLACK, newDeck, rankLabel,
           suitColor, drawSuit, drawCard };
})();