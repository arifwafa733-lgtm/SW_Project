// Keep the user at the same place after Save / Update / Delete.
// The page position (scroll + table page) is remembered before the form is sent
// and put back when the page comes back, so the page does not jump to the top.
var Position = (function () {
  var KEY = 'pos:restore', path = location.pathname;
  var onFormPage = /[?&](edit|new)=/.test(location.search);
  function scroller() {
    var c = document.querySelector('.content');
    return c && c.scrollHeight > c.clientHeight ? c : document.scrollingElement;
  }
  function now() {
    return {
      path: path,
      y: scroller().scrollTop,
      pages: Array.from(document.querySelectorAll('table[data-paginate]')).map(function (t) {
        return parseInt(t.dataset.page || '0', 10);
      })
    };
  }
  function put(name, value) { try { sessionStorage.setItem(name, JSON.stringify(value)); } catch (e) {} }
  function get(name) { try { return JSON.parse(sessionStorage.getItem(name)); } catch (e) { return null; } }
  function origin() { var o = get('pos:origin:' + path); return o && o.path === path ? o : null; }

  var pending = get(KEY);
  try { sessionStorage.removeItem(KEY); } catch (e) {}
  if (!pending || pending.path !== path || onFormPage) pending = null;

  // opening the Edit / Add page: remember where the list was
  document.addEventListener('click', function (e) {
    var a = e.target.closest('a.edit-btn, a.add-link');
    if (a && !onFormPage) put('pos:origin:' + path, now());
    // Cancel / Back to list on a form page: return to the same row
    var back = e.target.closest('a.clear-btn');
    if (back && onFormPage && origin() && new URL(back.href, location.href).pathname === path) put(KEY, origin());
  });
  // sending a form: come back to the same place
  document.addEventListener('submit', function (e) {
    var f = e.target;
    if ((f.method || '').toLowerCase() !== 'post' || f.dataset.confirm && !f.dataset.ok) return;
    var target = new URL(f.action || location.href, location.href).pathname;
    if (target !== path && !f.action.includes('/delete/')) return;
    put(KEY, onFormPage ? (origin() || now()) : now());
  });

  window.addEventListener('load', function () {
    if (!pending) return;
    var shift = 0;   // the green message at the top pushes the list down
    document.querySelectorAll('.content .message').forEach(function (m) {
      var st = getComputedStyle(m);
      shift += m.offsetHeight + parseFloat(st.marginBottom || 0);
    });
    scroller().scrollTop = pending.y + shift;
  });
  return { pending: pending };
})();

// Yes / No window instead of the browser's "127.0.0.1 says" popup
(function () {
  var box = document.getElementById('confirmBox');
  var pending = null;
  document.addEventListener('submit', function (e) {
    var form = e.target, msg = form.dataset.confirm;
    if (!msg || form.dataset.ok) return;
    e.preventDefault();
    pending = { form: form, button: e.submitter };
    document.getElementById('confirmText').textContent = msg;
    box.showModal();
  });
  document.getElementById('confirmNo').onclick = function () { box.close(); };
  document.getElementById('confirmYes').onclick = function () {
    box.close();
    pending.form.dataset.ok = '1';
    pending.form.requestSubmit(pending.button);
  };
})();

// show / hide password
document.addEventListener('click', function (e) {
  var eye = e.target.closest('[data-eye]');
  if (!eye) return;
  var input = eye.parentNode.querySelector('input');
  input.type = input.type === 'password' ? 'text' : 'password';
});

// long tables are split into pages
document.querySelectorAll('table[data-paginate]').forEach(function (table, index) {
  var rows = Array.from(table.tBodies[0].rows), size = 8, page = 0;
  var pages = Math.ceil(rows.length / size);
  if (pages < 2) return;
  var bar = document.createElement('div');
  bar.className = 'pager';
  table.after(bar);
  function button(label, target, on) {
    var b = document.createElement('button');
    b.type = 'button';
    b.textContent = label;
    b.disabled = target < 0 || target >= pages;
    if (on) b.className = 'on';
    b.onclick = function () { page = target; draw(); };
    bar.appendChild(b);
  }
  function draw() {
    table.dataset.page = page;
    rows.forEach(function (r, i) { r.hidden = Math.floor(i / size) !== page; });
    bar.textContent = '';
    button(TEXT.prev, page - 1);
    for (var i = 0; i < pages; i++) button(i + 1, i, i === page);
    button(TEXT.next, page + 1);
  }
  var saved = (Position.pending && Position.pending.pages || [])[index];
  if (saved >= 0 && saved < pages) page = saved;
  draw();
});
