/* ==========================================================================
   Dodolingo — shop behaviour
   Purchase and equip items over the JSON API, keeping the visible balances
   and owned/equipped states in sync without a page reload.
   ========================================================================== */
(function () {
  "use strict";

  function toast(message, type) {
    if (window.dodoToast) window.dodoToast(message, type);
  }

  function sound(name) {
    if (window.DodoSound) window.DodoSound.play(name);
  }

  function setBusy(button, busy) {
    if (!button) return;
    button.disabled = busy;
    if (busy) {
      button.dataset.label = button.textContent;
      button.textContent = "Working…";
      button.setAttribute("aria-busy", "true");
    } else {
      if (button.dataset.label) {
        button.textContent = button.dataset.label;
        delete button.dataset.label;
      }
      button.removeAttribute("aria-busy");
    }
  }

  function updateBalance(selector, value) {
    if (value == null) return;
    document.querySelectorAll(selector).forEach(function (node) {
      node.textContent = value;
    });
  }

  function syncBalances(data) {
    updateBalance("[data-shop-coins]", data.coins);
    updateBalance("[data-shop-hearts]", data.hearts);
    updateBalance("[data-shop-freezes]", data.streak_freezes);
    /* The header also shows coins and hearts. */
    document.querySelectorAll(".stat-pill--coins strong").forEach(function (node) {
      if (data.coins != null) node.textContent = data.coins;
    });
    document.querySelectorAll(".stat-pill--hearts strong").forEach(function (node) {
      if (data.hearts != null) node.textContent = data.hearts;
    });
  }

  function equippedBadge() {
    const badge = document.createElement("span");
    badge.className = "owned-badge";
    badge.innerHTML =
      '<svg class="icon" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m5 13 4 4L19 7"/></svg> Equipped';
    return badge;
  }

  function equipButton(url, type, value) {
    const button = document.createElement("button");
    button.className = "btn btn--ghost btn--sm js-equip";
    button.type = "button";
    button.textContent = "Equip";
    if (url) button.dataset.equipUrl = url;
    button.dataset.equipType = type || "";
    button.dataset.equipValue = value || "";
    return button;
  }

  /* Reflect the equipped cosmetic for one type across shop cards and the
     collection panel, without duplicating badges or equip buttons. */
  function syncEquipped(type, value) {
    if (!type) return;

    document.querySelectorAll("[data-shop-item]").forEach(function (card) {
      if (card.dataset.itemType !== type) return;
      if (!card.classList.contains("is-owned")) return;
      const footer = card.querySelector(".shop-item__footer");
      if (!footer) return;
      const price = footer.querySelector(".price");
      if (price) price.remove();
      const isEquipped = (card.dataset.itemValue || "") === (value || "");
      const badge = footer.querySelector(".owned-badge");
      const button = footer.querySelector(".js-equip");
      if (isEquipped) {
        if (button) button.replaceWith(equippedBadge());
        else if (!badge) footer.appendChild(equippedBadge());
      } else if (badge) {
        badge.replaceWith(
          equipButton(card.dataset.equipUrl, type, card.dataset.itemValue)
        );
      } else if (!button && card.dataset.equipUrl) {
        footer.appendChild(
          equipButton(card.dataset.equipUrl, type, card.dataset.itemValue)
        );
      }
    });

    document.querySelectorAll("[data-collection-item]").forEach(function (row) {
      if (row.dataset.itemType !== type) return;
      const isEquipped = (row.dataset.itemValue || "") === (value || "");
      const badge = row.querySelector(".owned-badge");
      const button = row.querySelector(".js-equip");
      if (isEquipped) {
        if (button) button.replaceWith(equippedBadge());
        else if (!badge) row.appendChild(equippedBadge());
      } else if (badge) {
        badge.replaceWith(
          equipButton(row.dataset.equipUrl, type, row.dataset.itemValue)
        );
      }
    });
  }

  function addCollectionItem(data) {
    if (!data || data.inventory_id == null) return;
    if (
      document.querySelector(
        '[data-collection-item][data-inventory-id="' + data.inventory_id + '"]'
      )
    ) {
      return;
    }

    let grid = document.querySelector(".collection-grid");
    if (!grid) {
      const empty = document.querySelector(".collection-panel .inline-empty");
      if (!empty) return;
      grid = document.createElement("div");
      grid.className = "collection-grid";
      empty.replaceWith(grid);
    }

    const row = document.createElement("div");
    row.className = "collection-item";
    row.dataset.collectionItem = "";
    row.dataset.inventoryId = data.inventory_id;
    row.dataset.itemType = data.payload_type || "";
    row.dataset.itemValue = data.payload_value || "";
    row.dataset.equipUrl = "/shop/equip/" + data.inventory_id;

    const icon = document.createElement("span");
    icon.className = "collection-item__icon";
    icon.style.setProperty("--item", data.color || "var(--primary)");
    icon.textContent = data.icon || "🎁";

    const copy = document.createElement("div");
    const name = document.createElement("strong");
    name.textContent = data.name || "New item";
    const type = document.createElement("small");
    const label = String(data.payload_type || "cosmetic");
    type.textContent = label.charAt(0).toUpperCase() + label.slice(1);
    copy.appendChild(name);
    copy.appendChild(type);

    row.appendChild(icon);
    row.appendChild(copy);
    row.appendChild(
      equipButton(row.dataset.equipUrl, data.payload_type, data.payload_value)
    );
    grid.prepend(row);
  }

  function updateOwnedQuantity(card, quantity) {
    if (!card) return;
    let tag = card.querySelector(".shop-item__owned");
    if (!tag) {
      tag = document.createElement("span");
      tag.className = "shop-item__owned";
      card.appendChild(tag);
    }
    tag.textContent = "✓ Owned ×" + quantity;
  }

  async function purchase(button) {
    const url = button.dataset.purchaseUrl;
    if (!url || !window.DodoAPI) return;
    setBusy(button, true);
    try {
      const data = await window.DodoAPI.fetch(url, { method: "POST" });
      syncBalances(data);
      toast(data.message || "Purchase complete!", "success");
      sound("purchase");

      const card = button.closest(".shop-item");
      const isCosmetic = button.dataset.cosmetic === "true";
      if (card) card.classList.add("is-owned");

      if (isCosmetic) {
        /* Cosmetic purchases equip immediately on the server. */
        if (card) {
          card.dataset.equipUrl = data.inventory_id
            ? "/shop/equip/" + data.inventory_id
            : "";
          button.remove();
        }
        addCollectionItem(data);
        syncEquipped(data.payload_type, data.payload_value);
      } else {
        /* Consumables stay purchasable — refresh their owned quantity. */
        setBusy(button, false);
        updateOwnedQuantity(card, data.quantity);
        if (card) {
          card.classList.add("is-purchased");
          window.setTimeout(function () {
            card.classList.remove("is-purchased");
          }, 1200);
        }
      }
    } catch (error) {
      toast(error.message || "That purchase could not be completed.", "error");
      sound("error");
      setBusy(button, false);
    }
  }

  async function equip(button) {
    const url = button.dataset.equipUrl;
    if (!url || !window.DodoAPI) return;
    const type = button.dataset.equipType;
    const value = button.dataset.equipValue;
    setBusy(button, true);
    try {
      const data = await window.DodoAPI.fetch(url, { method: "POST" });
      toast(data.message || "Item equipped!", "success");
      sound("success");
      syncEquipped(data.type || type, data.value || value);
    } catch (error) {
      toast(error.message || "That item could not be equipped.", "error");
      sound("error");
      setBusy(button, false);
    }
  }

  document.addEventListener("click", function (event) {
    const purchaseButton = event.target.closest(".js-purchase");
    if (purchaseButton) {
      event.preventDefault();
      if (purchaseButton.disabled) return;
      purchase(purchaseButton);
      return;
    }
    const equipButton = event.target.closest(".js-equip");
    if (equipButton) {
      event.preventDefault();
      if (equipButton.disabled) return;
      equip(equipButton);
    }
  });

  document.addEventListener("DOMContentLoaded", function () {
    const shop = document.querySelector(".shop-page");
    if (!shop) return;
    /* Anchor navigation gets a little click feedback. */
    document.querySelectorAll(".shop-tabs .chip").forEach(function (link) {
      link.addEventListener("click", function () {
        sound("click");
      });
    });
  });
})();
