(function () {
  var data = window.LINGG_TOKENS;

  function lookup(path, theme) {
    var parts = path.split('.');
    var root = parts.shift();
    var node;
    if (root === 'semantic') node = data.semantic[theme];
    else if (root === 'primitive') node = data.primitive;
    else if (root === 'component') node = data.component;
    else throw new Error('未知令牌层: ' + path);
    for (var i = 0; i < parts.length; i++) {
      if (node == null || !(parts[i] in node)) throw new Error('未知令牌: ' + path);
      node = node[parts[i]];
    }
    return node;
  }

  function resolve(path, theme, stack) {
    var seen = stack || new Set();
    if (seen.has(path)) throw new Error('令牌循环引用: ' + path);
    seen.add(path);
    var raw = lookup(path, theme);
    if (typeof raw !== 'string') throw new Error('令牌不是字符串: ' + path);
    var match = /^\{([^}]+)\}$/.exec(raw);
    return match ? resolve(match[1], theme, seen) : raw;
  }

  function kebab(text) {
    return text.replace(/([a-z0-9])([A-Z])/g, '$1-$2').toLowerCase();
  }

  function flatten(obj, prefix, out) {
    var keys = Object.keys(obj);
    for (var i = 0; i < keys.length; i++) {
      var key = keys[i];
      var path = prefix ? prefix + '.' + key : key;
      var value = obj[key];
      if (value && typeof value === 'object') flatten(value, path, out);
      else out.push([path, value]);
    }
    return out;
  }

  function buildSharedVars() {
    var out = [];
    var p = data.primitive;
    var groups = [
      ['font', '--font-'],
      ['fontSize', '--font-size-'],
      ['fontWeight', '--font-weight-'],
      ['lineHeight', '--line-height-'],
      ['letterSpacing', '--letter-spacing-'],
      ['spacing', '--spacing-'],
      ['radius', '--radius-'],
      ['size', '--size-'],
      ['motion', '--motion-'],
      ['zIndex', '--z-index-']
    ];
    groups.forEach(function (group) {
      var name = group[0];
      var prefix = group[1];
      Object.keys(p[name]).forEach(function (key) {
        out.push([prefix + kebab(key), p[name][key]]);
      });
    });
    Object.keys(p.color).forEach(function (name) {
      var value = p.color[name];
      if (typeof value === 'string') {
        out.push(['--color-' + name, value]);
      } else {
        Object.keys(value).forEach(function (step) {
          out.push(['--color-' + name + '-' + step, value[step]]);
        });
      }
    });
    flatten(data.component, '', []).forEach(function (entry) {
      var path = entry[0];
      var name = '--' + path.split('.').map(kebab).join('-');
      out.push([name, resolve('component.' + path, 'light')]);
    });
    return out;
  }

  function buildThemeVars(theme) {
    var out = [];
    var semantic = data.semantic[theme];
    Object.keys(semantic).forEach(function (group) {
      Object.keys(semantic[group]).forEach(function (key) {
        var name = group === 'color' ? '--color-' + key : '--' + group + '-' + key;
        out.push([name, resolve('semantic.' + group + '.' + key, theme)]);
      });
    });
    return out;
  }

  var css = [];
  css.push(':root {');
  buildSharedVars().forEach(function (entry) {
    css.push('  ' + entry[0] + ': ' + entry[1] + ';');
  });
  buildThemeVars('light').forEach(function (entry) {
    css.push('  ' + entry[0] + ': ' + entry[1] + ';');
  });
  css.push('}');
  css.push('[data-theme="dark"] {');
  buildThemeVars('dark').forEach(function (entry) {
    css.push('  ' + entry[0] + ': ' + entry[1] + ';');
  });
  css.push('}');

  var style = document.createElement('style');
  style.id = 'token-vars';
  style.textContent = css.join('\n');
  document.head.appendChild(style);

  var savedTheme = 'light';
  try { savedTheme = localStorage.getItem('lingg-theme') || 'light'; } catch (err) {}
  document.documentElement.dataset.theme = savedTheme === 'dark' ? 'dark' : 'light';

  window.LINGG = { data: data, resolve: resolve, lookup: lookup };
})();

function initPreview() {
  var root = document.documentElement;
  var L = window.LINGG;

  function escapeHtml(text) {
    return String(text).replace(/[&<>"']/g, function (ch) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch];
    });
  }

  /* 主题切换与令牌色板 */
  var themeToggle = document.getElementById('themeToggle');
  var themeLabel = document.getElementById('themeLabel');
  var themeIcon = document.getElementById('themeIcon');

  function renderScales() {
    var host = document.getElementById('primitiveScales');
    if (!host || host.childElementCount) return;
    var scales = [
      ['blue', 'blue 主色'],
      ['gray', 'gray 中性'],
      ['green', 'green 成功'],
      ['amber', 'amber 警告'],
      ['red', 'red 危险']
    ];
    host.innerHTML = '<div class="scale-list">' + scales.map(function (entry) {
      var name = entry[0];
      var steps = L.data.primitive.color[name];
      return '<div class="scale-row"><span class="scale-label">' + entry[1] + '</span><div class="scale-bar">' +
        Object.keys(steps).map(function (step) {
          var value = steps[step];
          return '<div class="scale-step" title="' + escapeHtml(value) + '"><div class="scale-chip" style="background:' + escapeHtml(value) + '"></div><span>' + step + '</span></div>';
        }).join('') + '</div></div>';
    }).join('') + '</div>';
  }

  function renderTokens(theme) {
    var host = document.getElementById('semanticSwatches');
    if (host) {
      var colors = L.data.semantic[theme].color;
      host.innerHTML = Object.keys(colors).map(function (key) {
        var value = L.resolve('semantic.color.' + key, theme);
        return '<div class="swatch" title="semantic.color.' + key + '"><span class="swatch-chip" style="background:' + escapeHtml(value) + '"></span><span class="swatch-meta"><span class="swatch-name">' + key + '</span><span class="swatch-value">' + escapeHtml(value) + '</span></span></div>';
      }).join('');
    }
    renderScales();
  }

  function applyTheme(theme, persist) {
    root.dataset.theme = theme;
    themeLabel.textContent = theme === 'dark' ? '浅色模式' : '深色模式';
    themeIcon.querySelector('use').setAttribute('href', theme === 'dark' ? '#i-sun' : '#i-moon');
    renderTokens(theme);
    if (persist) {
      try { localStorage.setItem('lingg-theme', theme); } catch (err) {}
    }
  }

  themeToggle.addEventListener('click', function () {
    applyTheme(root.dataset.theme === 'dark' ? 'light' : 'dark', true);
  });

  /* 窄屏侧边栏抽屉 */
  var sidebar = document.getElementById('sidebar');
  var sidebarToggle = document.getElementById('sidebarToggle');
  var sidebarClose = document.getElementById('sidebarClose');
  var sidebarMask = document.getElementById('sidebarMask');
  var narrowQuery = window.matchMedia('(max-width: 920px)');

  function setSidebar(open) {
    sidebar.classList.toggle('open', open);
    sidebarMask.classList.toggle('open', open);
    document.body.classList.toggle('sidebar-open', open);
    sidebarToggle.setAttribute('aria-expanded', open ? 'true' : 'false');
    if (open) {
      sidebarClose.focus();
    } else if (narrowQuery.matches && sidebar.contains(document.activeElement)) {
      sidebarToggle.focus();
    }
  }

  sidebarToggle.addEventListener('click', function () {
    setSidebar(!sidebar.classList.contains('open'));
  });
  sidebarClose.addEventListener('click', function () { setSidebar(false); });
  sidebarMask.addEventListener('click', function () { setSidebar(false); });
  sidebar.querySelectorAll('.nav-link').forEach(function (link) {
    link.addEventListener('click', function () {
      if (narrowQuery.matches) setSidebar(false);
    });
  });
  document.addEventListener('keydown', function (event) {
    if (event.key === 'Escape' && sidebar.classList.contains('open')) setSidebar(false);
  });
  var onNarrowChange = function (event) {
    if (!event.matches) setSidebar(false);
  };
  if (narrowQuery.addEventListener) narrowQuery.addEventListener('change', onNarrowChange);
  else if (narrowQuery.addListener) narrowQuery.addListener(onNarrowChange);

  /* Toast */
  var toastRegion = document.getElementById('toastRegion');
  var toastIcons = { success: 'i-check-circle', info: 'i-info', warning: 'i-alert-triangle', danger: 'i-alert-circle' };

  function showToast(type, message, duration) {
    var icon = toastIcons[type] || toastIcons.info;
    while (toastRegion.children.length >= 3) toastRegion.removeChild(toastRegion.firstElementChild);
    var item = document.createElement('div');
    item.className = 'toast-item';
    item.innerHTML = '<svg class="icon toast-' + type + '"><use href="#' + icon + '"></use></svg><span></span>';
    item.querySelector('span').textContent = message;
    toastRegion.appendChild(item);
    var ms = duration || (type === 'danger' ? 6000 : 3000);
    setTimeout(function () {
      item.classList.add('toast-out');
      setTimeout(function () { if (item.parentNode) item.parentNode.removeChild(item); }, 220);
    }, ms);
  }

  document.querySelectorAll('[data-toast]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      showToast(btn.dataset.toast, btn.dataset.message || '操作已完成');
    });
  });

  /* 对话框与抽屉 */
  var modalRoot = document.getElementById('modalRoot');
  var drawerRoot = document.getElementById('drawerRoot');
  var lastTrigger = null;

  function openOverlay(el, trigger) {
    lastTrigger = trigger || null;
    el.classList.add('open');
    el.setAttribute('aria-hidden', 'false');
    document.body.style.overflow = 'hidden';
    var focusable = el.querySelector('input:not([disabled]), button:not([data-close])');
    if (focusable) focusable.focus();
  }

  function closeOverlay(el) {
    el.classList.remove('open');
    el.setAttribute('aria-hidden', 'true');
    document.body.style.overflow = '';
    if (lastTrigger && typeof lastTrigger.focus === 'function') lastTrigger.focus();
    lastTrigger = null;
  }

  document.querySelectorAll('[data-open-modal]').forEach(function (btn) {
    btn.addEventListener('click', function () { openOverlay(modalRoot, btn); });
  });
  document.querySelectorAll('[data-open-drawer]').forEach(function (btn) {
    btn.addEventListener('click', function () { openOverlay(drawerRoot, btn); });
  });
  modalRoot.querySelectorAll('[data-close]').forEach(function (el) {
    el.addEventListener('click', function () { closeOverlay(modalRoot); });
  });
  drawerRoot.querySelectorAll('[data-close]').forEach(function (el) {
    el.addEventListener('click', function () { closeOverlay(drawerRoot); });
  });
  document.getElementById('modalSave').addEventListener('click', function () {
    closeOverlay(modalRoot);
    showToast('success', '项目已保存');
  });
  document.getElementById('drawerSave').addEventListener('click', function () {
    closeOverlay(drawerRoot);
    showToast('success', '通知设置已更新');
  });

  /* 气泡确认与菜单 */
  var popHost = document.querySelector('.popconfirm-host');
  var pop = document.getElementById('popconfirmDemo');
  var popToggle = document.querySelector('[data-popconfirm-toggle]');
  var menuWrap = document.querySelector('.menu-wrap');
  var menu = document.getElementById('demoMenu');
  var menuToggle = document.querySelector('[data-menu-toggle]');

  function closePopconfirm() {
    pop.classList.remove('open');
    pop.setAttribute('aria-hidden', 'true');
  }

  popToggle.addEventListener('click', function (event) {
    event.stopPropagation();
    var open = pop.classList.toggle('open');
    pop.setAttribute('aria-hidden', open ? 'false' : 'true');
  });
  pop.querySelector('[data-popconfirm-cancel]').addEventListener('click', closePopconfirm);
  pop.querySelector('[data-popconfirm-ok]').addEventListener('click', function () {
    closePopconfirm();
    showToast('success', '成员已移除');
  });

  menuToggle.addEventListener('click', function (event) {
    event.stopPropagation();
    var open = menu.classList.toggle('open');
    menuToggle.setAttribute('aria-expanded', open ? 'true' : 'false');
  });
  menu.querySelectorAll('.menu-item').forEach(function (item) {
    item.addEventListener('click', function () {
      menu.classList.remove('open');
      menuToggle.setAttribute('aria-expanded', 'false');
      showToast('info', item.dataset.message || ('已选择：' + item.dataset.label));
    });
  });

  document.addEventListener('click', function (event) {
    if (pop.classList.contains('open') && !popHost.contains(event.target)) closePopconfirm();
    if (menu.classList.contains('open') && !menuWrap.contains(event.target)) {
      menu.classList.remove('open');
      menuToggle.setAttribute('aria-expanded', 'false');
    }
  });

  document.addEventListener('keydown', function (event) {
    if (event.key !== 'Escape') return;
    if (modalRoot.classList.contains('open')) closeOverlay(modalRoot);
    else if (drawerRoot.classList.contains('open')) closeOverlay(drawerRoot);
    closePopconfirm();
    closeAllSelects();
    if (menu && menu.classList.contains('open')) {
      menu.classList.remove('open');
      menuToggle.setAttribute('aria-expanded', 'false');
    }
  });

  /* 标签页 */
  document.querySelectorAll('.tabs').forEach(function (tabs) {
    tabs.querySelectorAll('.tab').forEach(function (tab) {
      tab.addEventListener('click', function () {
        var demo = tabs.closest('.tabs-demo');
        tabs.querySelectorAll('.tab').forEach(function (item) {
          var active = item === tab;
          item.classList.toggle('active', active);
          item.setAttribute('aria-selected', active ? 'true' : 'false');
        });
        demo.querySelectorAll('.tab-panel').forEach(function (panel) {
          panel.hidden = panel.dataset.panel !== tab.dataset.tab;
        });
      });
    });
  });

  /* 滑块填充比例 */
  document.querySelectorAll('.slider').forEach(function (slider) {
    var out = slider.closest('.slider-demo').querySelector('.slider-value');
    var update = function () {
      var min = Number(slider.min || 0);
      var max = Number(slider.max || 100);
      var value = Number(slider.value);
      var pct = max > min ? ((value - min) / (max - min)) * 100 : 0;
      slider.style.setProperty('--fill', pct + '%');
      if (out) out.textContent = value + (slider.dataset.unit || '');
    };
    slider.addEventListener('input', update);
    update();
  });

  /* 树形控件 */
  document.querySelectorAll('.tree-toggle').forEach(function (toggle) {
    toggle.addEventListener('click', function (event) {
      event.stopPropagation();
      var node = toggle.closest('.tree-node');
      var children = null;
      for (var i = 0; i < node.children.length; i++) {
        if (node.children[i].classList.contains('tree-children')) {
          children = node.children[i];
          break;
        }
      }
      if (!children) return;
      children.classList.toggle('hidden');
      toggle.classList.toggle('collapsed', children.classList.contains('hidden'));
    });
  });
  document.querySelectorAll('.tree-item').forEach(function (item) {
    item.addEventListener('click', function () {
      var tree = item.closest('.tree');
      tree.querySelectorAll('.tree-item.selected').forEach(function (el) { el.classList.remove('selected'); });
      item.classList.add('selected');
    });
  });

  /* 上传 */
  var dropzone = document.getElementById('dropzone');
  var fileInput = document.getElementById('fileInput');
  var fileList = document.getElementById('fileList');

  function formatSize(bytes) {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return Math.max(1, Math.round(bytes / 1024)) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
  }

  function addFiles(files) {
    Array.prototype.slice.call(files).forEach(function (file) {
      var item = document.createElement('div');
      item.className = 'file-item';
      item.innerHTML = '<svg class="icon"><use href="#i-file"></use></svg><span class="file-name"></span><span class="caption"></span><button class="btn btn-ghost btn-icon btn-icon-sm" type="button" aria-label="移除文件"><svg class="icon"><use href="#i-x"></use></svg></button>';
      item.querySelector('.file-name').textContent = file.name;
      item.querySelector('.file-name').title = file.name;
      item.querySelector('.caption').textContent = formatSize(file.size);
      item.querySelector('button').addEventListener('click', function () { item.remove(); });
      fileList.appendChild(item);
    });
  }

  dropzone.addEventListener('click', function () { fileInput.click(); });
  ['dragenter', 'dragover'].forEach(function (name) {
    dropzone.addEventListener(name, function (event) {
      event.preventDefault();
      dropzone.classList.add('dragging');
    });
  });
  ['dragleave', 'drop'].forEach(function (name) {
    dropzone.addEventListener(name, function (event) {
      event.preventDefault();
      dropzone.classList.remove('dragging');
    });
  });
  dropzone.addEventListener('drop', function (event) {
    if (event.dataTransfer && event.dataTransfer.files) addFiles(event.dataTransfer.files);
  });
  fileInput.addEventListener('change', function () {
    addFiles(fileInput.files);
    fileInput.value = '';
  });

  /* 日期时间选择 */
  var today = new Date();
  var calYear = today.getFullYear();
  var calMonth = today.getMonth();
  var calSelected = new Date(today.getFullYear(), today.getMonth(), today.getDate());
  var calTitle = document.getElementById('calTitle');
  var calGrid = document.getElementById('calGrid');

  function sameDay(a, b) {
    return a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate();
  }

  function renderCalendar() {
    calTitle.textContent = calYear + ' 年 ' + (calMonth + 1) + ' 月';
    calGrid.innerHTML = '';
    var first = new Date(calYear, calMonth, 1);
    var firstIndex = (first.getDay() + 6) % 7;
    var daysInMonth = new Date(calYear, calMonth + 1, 0).getDate();
    var prevDays = new Date(calYear, calMonth, 0).getDate();
    var total = Math.ceil((firstIndex + daysInMonth) / 7) * 7;
    for (var i = 0; i < total; i++) {
      var cell = document.createElement('button');
      cell.type = 'button';
      cell.className = 'dp-cell';
      var date;
      if (i < firstIndex) {
        date = new Date(calYear, calMonth - 1, prevDays - firstIndex + i + 1);
        cell.classList.add('muted');
      } else if (i >= firstIndex + daysInMonth) {
        date = new Date(calYear, calMonth + 1, i - firstIndex - daysInMonth + 1);
        cell.classList.add('muted');
      } else {
        date = new Date(calYear, calMonth, i - firstIndex + 1);
      }
      cell.textContent = String(date.getDate());
      if (sameDay(date, today)) cell.classList.add('today');
      if (calSelected && sameDay(date, calSelected)) cell.classList.add('selected');
      (function (value) {
        cell.addEventListener('click', function () {
          calSelected = value;
          if (value.getMonth() !== calMonth || value.getFullYear() !== calYear) {
            calYear = value.getFullYear();
            calMonth = value.getMonth();
          }
          renderCalendar();
        });
      })(date);
      calGrid.appendChild(cell);
    }
  }

  document.getElementById('calPrev').addEventListener('click', function () {
    calMonth -= 1;
    if (calMonth < 0) { calMonth = 11; calYear -= 1; }
    renderCalendar();
  });
  document.getElementById('calNext').addEventListener('click', function () {
    calMonth += 1;
    if (calMonth > 11) { calMonth = 0; calYear += 1; }
    renderCalendar();
  });

  var hourSelect = document.getElementById('calHour');
  var minuteSelect = document.getElementById('calMinute');
  for (var h = 0; h < 24; h++) {
    var hourOpt = document.createElement('option');
    var hourValue = (h < 10 ? '0' : '') + h;
    hourOpt.value = hourValue;
    hourOpt.textContent = hourValue + ' 时';
    if (h === 9) hourOpt.selected = true;
    hourSelect.appendChild(hourOpt);
  }
  [0, 15, 30, 45].forEach(function (minute) {
    var minuteOpt = document.createElement('option');
    var minuteValue = (minute < 10 ? '0' : '') + minute;
    minuteOpt.value = minuteValue;
    minuteOpt.textContent = minuteValue + ' 分';
    if (minute === 30) minuteOpt.selected = true;
    minuteSelect.appendChild(minuteOpt);
  });
  renderCalendar();

  /* 自定义下拉选择 */
  function closeSelectWrap(wrap, focusTrigger) {
    if (!wrap || !wrap.classList.contains('open')) return;
    wrap.classList.remove('open');
    var trigger = wrap.querySelector('.select-trigger');
    var panel = wrap.querySelector('.select-menu');
    if (trigger) {
      trigger.setAttribute('aria-expanded', 'false');
      trigger.removeAttribute('aria-activedescendant');
      if (focusTrigger) trigger.focus();
    }
    if (panel) {
      panel.classList.remove('open');
      panel.setAttribute('aria-hidden', 'true');
    }
  }

  function closeAllSelects(except) {
    document.querySelectorAll('.select-wrap.open').forEach(function (wrap) {
      if (wrap !== except) closeSelectWrap(wrap, false);
    });
  }

  function enhanceSelect(select) {
    var wrap = select.closest('.select-wrap');
    if (!wrap) return;
    select.classList.add('select-native');
    select.tabIndex = -1;
    select.setAttribute('aria-hidden', 'true');

    var baseId = select.id || 'lingg-select';
    var triggerId = baseId + '-trigger';
    var label = select.id ? document.querySelector('label[for="' + select.id + '"]') : null;
    if (label) label.setAttribute('for', triggerId);

    var trigger = document.createElement('button');
    trigger.type = 'button';
    trigger.id = triggerId;
    trigger.className = 'input select-trigger';
    trigger.setAttribute('aria-haspopup', 'listbox');
    trigger.setAttribute('aria-expanded', 'false');
    var triggerLabel = document.createElement('span');
    trigger.appendChild(triggerLabel);
    if (select.getAttribute('aria-label')) trigger.setAttribute('aria-label', select.getAttribute('aria-label'));

    var panel = document.createElement('div');
    panel.className = 'menu select-menu';
    panel.setAttribute('role', 'listbox');
    panel.setAttribute('aria-hidden', 'true');

    var options = [];
    var activeIndex = -1;

    function selectedIndex() {
      for (var i = 0; i < select.options.length; i++) {
        if (select.options[i].value === select.value) return i;
      }
      return select.selectedIndex >= 0 ? select.selectedIndex : 0;
    }

    function syncSelection() {
      var index = selectedIndex();
      triggerLabel.textContent = select.options[index] ? select.options[index].textContent : '';
      options.forEach(function (item, i) {
        item.setAttribute('aria-selected', i === index ? 'true' : 'false');
      });
    }

    function setActive(index) {
      if (!options.length) return;
      activeIndex = Math.max(0, Math.min(options.length - 1, index));
      options.forEach(function (item, i) { item.classList.toggle('active', i === activeIndex); });
      if (options[activeIndex]) trigger.setAttribute('aria-activedescendant', options[activeIndex].id);
    }

    function choose(index) {
      if (!select.options[index] || select.options[index].disabled) return;
      select.selectedIndex = index;
      select.dispatchEvent(new Event('change', { bubbles: true }));
      closeSelectWrap(wrap, true);
    }

    function openSelect() {
      if (select.disabled) return;
      closeAllSelects(wrap);
      wrap.classList.add('open');
      panel.classList.add('open');
      panel.setAttribute('aria-hidden', 'false');
      trigger.setAttribute('aria-expanded', 'true');
      setActive(selectedIndex());
      var active = options[activeIndex];
      if (active && active.scrollIntoView) active.scrollIntoView({ block: 'nearest' });
    }

    Array.prototype.forEach.call(select.options, function (option, index) {
      var item = document.createElement('button');
      item.type = 'button';
      item.className = 'menu-item select-option';
      item.id = triggerId + '-option-' + index;
      item.setAttribute('role', 'option');
      item.setAttribute('aria-selected', 'false');
      var text = document.createElement('span');
      text.className = 'select-option-label';
      text.textContent = option.textContent;
      item.appendChild(text);
      item.insertAdjacentHTML('beforeend', '<svg class="icon select-check" aria-hidden="true"><use href="#i-check"></use></svg>');
      if (option.disabled) item.disabled = true;
      item.addEventListener('click', function () { choose(index); });
      item.addEventListener('mouseenter', function () { setActive(index); });
      panel.appendChild(item);
      options.push(item);
    });

    trigger.addEventListener('click', function (event) {
      event.stopPropagation();
      if (wrap.classList.contains('open')) closeSelectWrap(wrap, true);
      else openSelect();
    });

    trigger.addEventListener('keydown', function (event) {
      var open = wrap.classList.contains('open');
      if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
        event.preventDefault();
        if (!open) {
          openSelect();
          return;
        }
        setActive(activeIndex + (event.key === 'ArrowDown' ? 1 : -1));
        if (options[activeIndex] && options[activeIndex].scrollIntoView) options[activeIndex].scrollIntoView({ block: 'nearest' });
      } else if (event.key === 'Home' && open) {
        event.preventDefault();
        setActive(0);
      } else if (event.key === 'End' && open) {
        event.preventDefault();
        setActive(options.length - 1);
      } else if (event.key === 'Enter' || event.key === ' ') {
        event.preventDefault();
        if (!open) openSelect();
        else choose(activeIndex);
      } else if (event.key === 'Escape' && open) {
        closeSelectWrap(wrap, true);
      } else if (event.key === 'Tab' && open) {
        closeSelectWrap(wrap, false);
      }
    });

    if (select.disabled) {
      trigger.disabled = true;
      wrap.classList.add('disabled');
    }

    wrap.insertBefore(trigger, select);
    wrap.appendChild(panel);
    select.addEventListener('change', syncSelection);
    document.addEventListener('click', function (event) {
      if (wrap.classList.contains('open') && !wrap.contains(event.target)) closeSelectWrap(wrap, false);
    });
    syncSelection();
  }

  document.querySelectorAll('.select-wrap select').forEach(function (select) {
    enhanceSelect(select);
  });

  /* 数字输入步进 */
  document.querySelectorAll('.number-wrap').forEach(function (wrap) {
    var input = wrap.querySelector('input[type="number"]');
    var upBtn = wrap.querySelector('[data-number-step="1"]');
    var downBtn = wrap.querySelector('[data-number-step="-1"]');
    if (!input || !upBtn || !downBtn) return;

    function decimalPlaces(value) {
      var text = String(value || '');
      var exp = text.toLowerCase().indexOf('e-');
      if (exp !== -1) return Math.max(0, Number(text.slice(exp + 2)) || 0);
      var dot = text.indexOf('.');
      return dot === -1 ? 0 : text.length - dot - 1;
    }

    function clamp(value) {
      var min = input.min === '' ? -Infinity : Number(input.min);
      var max = input.max === '' ? Infinity : Number(input.max);
      if (!isNaN(min)) value = Math.max(min, value);
      if (!isNaN(max)) value = Math.min(max, value);
      return value;
    }

    function syncButtons() {
      var min = input.min === '' ? -Infinity : Number(input.min);
      var max = input.max === '' ? Infinity : Number(input.max);
      var value = Number(input.value);
      var isEmpty = input.value === '' || isNaN(value);
      downBtn.disabled = input.disabled || (!isEmpty && !isNaN(min) && value <= min);
      upBtn.disabled = input.disabled || (!isEmpty && !isNaN(max) && value >= max);
    }

    function stepBy(direction) {
      if (input.disabled) return;
      var step = Number(input.step);
      if (isNaN(step) || step <= 0) step = 1;
      var min = input.min === '' ? -Infinity : Number(input.min);
      var decimals = Math.max(decimalPlaces(input.step), decimalPlaces(input.value));
      var next;
      if (input.value === '' || isNaN(Number(input.value))) {
        next = isFinite(min) ? min : 0;
      } else {
        next = Number(input.value) + direction * step;
      }
      next = clamp(next);
      input.value = decimals > 0 ? next.toFixed(decimals) : String(next);
      input.dispatchEvent(new Event('input', { bubbles: true }));
      input.dispatchEvent(new Event('change', { bubbles: true }));
      syncButtons();
    }

    upBtn.addEventListener('mousedown', function (event) { event.preventDefault(); });
    downBtn.addEventListener('mousedown', function (event) { event.preventDefault(); });
    upBtn.addEventListener('click', function () { stepBy(1); });
    downBtn.addEventListener('click', function () { stepBy(-1); });
    input.addEventListener('input', syncButtons);
    input.addEventListener('change', syncButtons);
    syncButtons();
  });

  /* 分栏拖拽 */
  document.querySelectorAll('.split-demo').forEach(function (split) {
    var divider = split.querySelector('.split-divider');
    var panes = split.querySelectorAll('.split-pane');
    if (!divider || panes.length < 2) return;
    divider.addEventListener('pointerdown', function (event) {
      if (window.matchMedia('(max-width: 768px)').matches) return;
      event.preventDefault();
      var rect = split.getBoundingClientRect();
      var dividerWidth = divider.getBoundingClientRect().width;
      var total = rect.width - dividerWidth;
      var startLeft = panes[0].getBoundingClientRect().width;
      var startX = event.clientX;
      divider.classList.add('dragging');
      if (divider.setPointerCapture) divider.setPointerCapture(event.pointerId);
      function onMove(moveEvent) {
        var left = Math.max(120, Math.min(total - 120, startLeft + moveEvent.clientX - startX));
        split.style.gridTemplateColumns = left + 'px ' + dividerWidth + 'px ' + (total - left) + 'px';
      }
      function onUp(upEvent) {
        divider.classList.remove('dragging');
        divider.removeEventListener('pointermove', onMove);
        divider.removeEventListener('pointerup', onUp);
        divider.removeEventListener('pointercancel', onUp);
        if (divider.releasePointerCapture && divider.hasPointerCapture(upEvent.pointerId)) divider.releasePointerCapture(upEvent.pointerId);
      }
      divider.addEventListener('pointermove', onMove);
      divider.addEventListener('pointerup', onUp);
      divider.addEventListener('pointercancel', onUp);
    });
  });

  /* 分页与侧边导航示例 */
  document.querySelectorAll('.pagination').forEach(function (pager) {
    pager.addEventListener('click', function (event) {
      var btn = event.target.closest('.page-btn');
      if (!btn) return;
      var pageBtns = Array.prototype.slice.call(pager.querySelectorAll('.page-btn[data-page]'));
      var target = null;
      if (btn.dataset.page) {
        target = btn;
      } else if (btn.dataset.pageStep) {
        var currentIndex = -1;
        pageBtns.forEach(function (item, index) {
          if (item.classList.contains('active')) currentIndex = index;
        });
        if (currentIndex < 0) return;
        var nextIndex = Math.min(pageBtns.length - 1, Math.max(0, currentIndex + Number(btn.dataset.pageStep)));
        target = pageBtns[nextIndex];
      }
      if (!target) return;
      pageBtns.forEach(function (item) { item.classList.toggle('active', item === target); });
    });
  });

  document.querySelectorAll('.mini-side .nav-link').forEach(function (link) {
    link.addEventListener('click', function (event) {
      event.preventDefault();
      var parent = link.parentNode;
      Array.prototype.slice.call(parent.querySelectorAll('.nav-link')).forEach(function (item) { item.classList.remove('active'); });
      link.classList.add('active');
    });
  });

  /* 其他初始化 */
  document.querySelectorAll('.card-interactive').forEach(function (card) {
    card.addEventListener('keydown', function (event) {
      if (event.key === 'Enter' || event.key === ' ') {
        event.preventDefault();
        card.click();
      }
    });
  });

  var indeterminate = document.getElementById('cbIndeterminate');
  if (indeterminate) indeterminate.indeterminate = true;

  var navLinks = document.querySelectorAll('.sidebar .nav-link');
  var sections = document.querySelectorAll('main .section');
  if ('IntersectionObserver' in window) {
    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        navLinks.forEach(function (link) {
          link.classList.toggle('active', link.getAttribute('href') === '#' + entry.target.id);
        });
      });
    }, { rootMargin: '-15% 0px -75% 0px', threshold: 0 });
    sections.forEach(function (section) { observer.observe(section); });
  }

  var saved = 'light';
  try { saved = localStorage.getItem('lingg-theme') || 'light'; } catch (err) {}
  applyTheme(saved === 'dark' ? 'dark' : 'light', false);
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', initPreview);
} else {
  initPreview();
}
