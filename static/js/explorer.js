(function () {
  var dataNode = document.getElementById("treedata");
  if (!dataNode) {
    return;
  }
  var data = JSON.parse(dataNode.textContent);
  var parents = {};
  var kids = {};
  document.querySelectorAll(".edge[data-from]").forEach(function (e) {
    var f = e.getAttribute("data-from");
    var t = e.getAttribute("data-to");
    parents[t] = f;
    (kids[f] = kids[f] || []).push(t);
  });
  var panel = document.getElementById("panelbody");
  var basisLabel = panel.getAttribute("data-basis-label") || "";
  function kin(key) {
    var s = {};
    var q = [key];
    while (q.length) {
      var k = q.pop();
      if (s[k]) {
        continue;
      }
      s[k] = 1;
      if (parents[k]) {
        q.push(parents[k]);
      }
      (kids[k] || []).forEach(function (c) {
        q.push(c);
      });
    }
    return s;
  }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) {
      e.className = cls;
    }
    if (text != null) {
      e.textContent = text;
    }
    return e;
  }
  function select(key) {
    var fam = kin(key);
    document.querySelectorAll(".node").forEach(function (g) {
      g.classList.toggle("dim", !fam[g.getAttribute("data-key")]);
      g.classList.toggle("sel", g.getAttribute("data-key") === key);
    });
    document.querySelectorAll(".edge").forEach(function (e) {
      e.classList.toggle(
        "dim",
        !(fam[e.getAttribute("data-from")] && fam[e.getAttribute("data-to")])
      );
    });
    var d = data[key] || { title: key, sub: "", prov: "", basis: "", rows: {} };
    panel.textContent = "";
    panel.appendChild(el("h3", null, d.title));
    if (d.sub) {
      panel.appendChild(el("p", "help", d.sub));
    }
    if (d.prov) {
      var chip = el("span", "st st-" + d.prov, d.prov);
      var pw = el("p", null, null);
      pw.appendChild(chip);
      panel.appendChild(pw);
    }
    if (d.basis) {
      panel.appendChild(el("p", null, basisLabel + ": " + d.basis));
    }
    var ks = Object.keys(d.rows || {});
    if (ks.length) {
      var ul = el("ul", null, null);
      ks.forEach(function (k) {
        var li = el("li", null, null);
        li.appendChild(el("b", null, k + ": "));
        li.appendChild(document.createTextNode(d.rows[k]));
        ul.appendChild(li);
      });
      panel.appendChild(ul);
    }
  }
  var nodes = Array.prototype.slice.call(document.querySelectorAll(".node"));
  function pos(g, name) {
    return parseInt(g.getAttribute(name), 10);
  }
  // The next node in a direction: the same column for Up and Down, the nearest row in the
  // next column for Left and Right.
  function neighbour(from, key) {
    var col = pos(from, "data-col");
    var row = pos(from, "data-row");
    var best = null;
    nodes.forEach(function (g) {
      var c = pos(g, "data-col");
      var r = pos(g, "data-row");
      var rank = null;
      if (key === "ArrowDown" && c === col && r > row) {
        rank = r - row;
      } else if (key === "ArrowUp" && c === col && r < row) {
        rank = row - r;
      } else if (key === "ArrowRight" && c > col) {
        rank = (c - col) * 1000 + Math.abs(r - row);
      } else if (key === "ArrowLeft" && c < col) {
        rank = (col - c) * 1000 + Math.abs(r - row);
      }
      if (rank !== null && (best === null || rank < best.rank)) {
        best = { node: g, rank: rank };
      }
    });
    return best && best.node;
  }
  nodes.forEach(function (g) {
    g.addEventListener("click", function () {
      select(g.getAttribute("data-key"));
    });
    g.addEventListener("keydown", function (ev) {
      if (ev.key === "Enter" || ev.key === " ") {
        ev.preventDefault();
        select(g.getAttribute("data-key"));
        return;
      }
      if (ev.key.indexOf("Arrow") === 0) {
        var next = neighbour(g, ev.key);
        if (next) {
          ev.preventDefault();
          next.focus();
        }
      }
    });
  });
  document.getElementById("canvas").addEventListener("click", function (ev) {
    if (!ev.target.closest(".node")) {
      document.querySelectorAll(".dim,.sel").forEach(function (n) {
        n.classList.remove("dim", "sel");
      });
    }
  });
  document.getElementById("focusbtn").addEventListener("click", function () {
    document.body.classList.toggle("focus");
  });
  var picks = document.querySelectorAll("select[data-autosubmit]");
  picks.forEach(function (s) {
    s.addEventListener("change", function () {
      if (!s.value) {
        return;
      }
      picks.forEach(function (other) {
        if (other !== s) {
          other.value = "";
        }
      });
      s.form.submit();
    });
  });
  var r0 = document.querySelector(".node.root");
  if (r0) {
    select(r0.getAttribute("data-key"));
  }
})();
