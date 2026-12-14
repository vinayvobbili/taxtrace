// -- view only (`taxtrace ui --view budget,insights`): just those tabs, and none of the controls that change something.
// The server refuses everything else anyway (share.py); this only takes away what would fail.
if (VIEW_ONLY) {
  for (const a of $("tabs").querySelectorAll("a[data-view]")) a.classList.toggle("vo-off", !VIEW_ONLY.includes(a.dataset.view));
  $("shield").classList.add("vo");
  $("shield").title = "A read-only page: it shows these tabs and nothing on it can be changed from here.";
  $("shield").querySelector("svg").innerHTML = '<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>';
  $("shield-text").textContent = "View only";
}
