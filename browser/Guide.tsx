import { useRef } from "react";

export default function Guide() {
  const ref = useRef<HTMLDialogElement>(null);
  return <>
    <button type="button" className="rules-toggle" aria-label="How to play" onClick={() => ref.current?.showModal()}><span>How to play</span></button>
    <dialog className="practice-guide" ref={ref} aria-labelledby="guide-title">
      <form method="dialog"><button autoFocus>Close</button></form>
      <h2 id="guide-title">Your first game</h2>
      <p>You’re Red. Reach 10 victory points on your turn to win. A settlement is worth 1 point and a city is worth 2.</p>
      <h3>Place your first two settlements</h3>
      <p>Choose a marked corner, then a dashed road next to it. After everyone places once, the order reverses. Try to reach a mix of resources and dice numbers. More dots mean more frequent rolls.</p>
      <h3>On your turn</h3>
      <p>Roll the dice. The banner shows who rolled and the cards each player gained. Tap the corner dice to review any roll and its payouts. Open Turn log for builds, cards spent, payouts and steals. Tap an offer’s replies to see who countered or declined. On a phone, tap the latest move to open the log. The Trades tab shows both sides of every completed trade. Gold highlights mark matching unblocked tiles and resources. A plus sign shows how many cards you received. Everyone with a settlement on a matching tile gets a resource. A city earns two. Trade for missing cards, build, then end your turn. Check the player names on an offer to see who accepted, declined or countered. Choose Accept, Decline or Counteroffer. Only the proposer can complete the trade by choosing a partner.</p>
      <dl>
        <dt>Road</dt><dd>1 wood + 1 brick</dd>
        <dt>Settlement</dt><dd>1 wood + 1 brick + 1 sheep + 1 wheat</dd>
        <dt>City upgrade</dt><dd>3 ore + 2 wheat</dd>
        <dt>Development card</dt><dd>1 ore + 1 sheep + 1 wheat</dd>
      </dl>
      <p>New settlements must connect to your roads and be at least two edges from any building.</p>
      <h3>Use a port</h3>
      <p>Tap a port sign to highlight its two corners. Build on either marked corner to use the port. A 2:1 port takes two of the pictured resource for one other card. An anchor means you can trade three of any one resource for one other card.</p>
      <h3>When a seven is rolled</h3>
      <p>Players with more than seven cards discard half, rounded down. Tap a circled tile to move the robber and block production. If you can steal from multiple neighbors, choose one.</p>
      <h3>Bonus points</h3>
      <p>Tap a development card beside your resources to inspect it. On small screens, tap Devs to open your hand. A gold border means it’s ready. You can play one per turn, starting the turn after you buy it. Victory Points count automatically. Helmets by each player show Knights already played.</p>
      <p>Longest Road and Largest Army are worth two points each. Be first to connect five roads or play three Knights. To take an award, beat the current holder. Your first number is public. A total in parentheses includes your hidden victory points and is visible only to you during play.</p>
      <p>The stacks at the top show the bank’s supply. Three cards mean plenty, two mean the supply is getting lower, and one means it’s running low. A crossed-out card means the bank is out.</p>
      <p>Open Table on a phone to see building costs and practice controls. Choose Manual under Bot pace to step through moves. Use Home to leave the table and Resume game in this browser to return.</p>
      <small>Independent practice project powered by <a href="https://github.com/bcollazo/catanatron" target="_blank" rel="noreferrer">Catanatron</a> and Pyodide. <a href="https://github.com/azoghby/optimizing_catan_bots" target="_blank" rel="noreferrer">Source code</a> · <a href="./LICENSE.txt" target="_blank" rel="noreferrer">Engine license</a></small>
    </dialog>
  </>;
}
