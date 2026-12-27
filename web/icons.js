const paths = {
  down:'M6 9l6 6 6-6', right:'m9 5 7 7-7 7', help:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0zM9 9a3 3 0 1 1 4.5 2.6c-1 .6-1.5 1.1-1.5 2.4M12 17h.01',
  import:'M3 14v5a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-5M12 3v13M6 9l6-6 6 6',
  export:'M3 15v4a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-4M12 3v13M6 10l6 6 6-6',
  list:'M3 4h5v5H3zM12 5h9m-9 3h6M3 15h5v5H3zM12 16h9m-9 3h6',
  folder:'M2 6q0-2 2-2h5l3 3h8q2 0 2 2v9q0 2-2 2H4q-2 0-2-2z',
  paste:'M8 5H5q-1 0-1 2v13q0 1 2 1h12q2 0 2-2V7q0-2-2-2h-2M8 3h8v5H8zM8 13h8M8 17h5',
  box:'M4 5h16q2 0 2 2v10q0 2-2 2H4q-2 0-2-2V7q0-2 2-2z',
  magic:'M10 4Q9 12 2 13q7 1 8 9 1-8 8-9-7-1-8-9zM19 2v6m-3-3h6M20 17v4m-2-2h4',
  play:'M6 4q0-1 1-.5L20 11q1.5 1 0 2L7 20.5q-1 .5-1-.5z',
  pause:'M6 4h4v16H6zM15 4h4v16h-4z', prev:'M5 5v14M19 5 8 12l11 7z',next:'M19 5v14M5 5l11 7-11 7z',
  full:'M3 9V4h5m8 0h5v5m0 6v5h-5M3 15v5h5',
  sound:'M3 9h4l5-4v14l-5-4H3zM16 8q4 4 0 8m3-11q7 7 0 14',mute:'M3 9h4l5-4v14l-5-4H3zM17 10l5 5m0-5-5 5',
  tracks:'M4 3v18M9 6h12v5H9zM9 15h8v5H9z',
  undo:'M9 5l-6 6 6 6M3 11h11q7 0 7 8',redo:'M15 5l6 6-6 6m6-6H10q-7 0-7 8',
  trim:'M9 7a3 3 0 1 1-6 0 3 3 0 1 1 6 0zM9 17a3 3 0 1 1-6 0 3 3 0 1 1 6 0zM8 9l13 11M8 15 21 4',
  minus:'M5 12h14', plus:'M5 12h14M12 5v14', close:'M6 6l12 12M18 6 6 18',
  tick:'M4 12l5 5L20 6',cloud:'M7 18H6a4 4 0 0 1-1-8 7 7 0 0 1 13.8 0 4 4 0 0 1-.8 8h-1M9 15l2 2 4-5',
  drag:'M9 6h.1M15 6h.1M9 12h.1M15 12h.1M9 18h.1M15 18h.1',
  edit:'M14 5l5 5m-3-7 5 5-12 12-6 1 1-6z',refresh:'M21 11a9 9 0 1 0-2.4 7M21 4v7h-7',
  film:'M3 4h18v16H3zM7 4v16M17 4v16M3 10h4m-4 5h4m10-5h4m-4 5h4',
  more:'M5 12h.01M12 12h.01M19 12h.01',up:'M5 12l7-7 7 7M12 5v15',arrow:'M5 12l7 7 7-7M12 19V5'
};
function icon(key,size=17) {
  return '<svg width="'+size+'" height="'+size+'" viewBox="0 0 24 24" aria-hidden="true" stroke="currentColor" stroke-width="'+(['drag','more'].includes(key)?3:1.8)+'" stroke-linecap="round" stroke-linejoin="round" fill="'+(['play','pause','prev','next'].includes(key)?'currentColor':'none')+'"><path d="'+paths[key]+'"/></svg>';
}
document.querySelectorAll('[data-i]').forEach(el=>el.outerHTML=icon(el.dataset.i));
