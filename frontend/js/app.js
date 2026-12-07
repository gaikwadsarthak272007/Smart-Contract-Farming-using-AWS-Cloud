/**
 * AgriContract Cloud — Smart Contract Farming Through AWS Cloud
 * Frontend Application Controller
 */

const app = {
  token: localStorage.getItem("scf_token") || null,
  user: null,
  authRole: "farmer",
  authMode: "login",
  activeTab: null,
  contractFilter: "All",
  allContracts: [],
  marketplaceCrops: [],
  selectedCropForInterest: null,
  farmerMap: null,
  farmerMarker: null,
  buyerMap: null,
  buyerMapVisible: false,
  awsChart: null,

  async init() {
    this.loadPublicStats();
    this.runHeroSimulator();
    if (this.token) {
      try {
        const data = await this.api("/api/auth/me");
        this.user = data.user;
        this.enterDashboard();
      } catch {
        this.logout(true);
      }
    }
  },

  // ---------------- API & Toast Helpers ----------------
  async api(path, options = {}) {
    const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
    if (this.token) headers["Authorization"] = `Bearer ${this.token}`;
    const res = await fetch(path, { ...options, headers });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data.detail || "Request failed");
    }
    return data;
  },

  toast(msg, isError = false) {
    const box = document.getElementById("toastContainer");
    const el = document.createElement("div");
    el.className = `toast ${isError ? "error" : ""}`;
    el.textContent = msg;
    box.appendChild(el);
    setTimeout(() => el.remove(), 3800);
  },

  formatINR(num) {
    return "₹" + Number(num || 0).toLocaleString("en-IN", { maximumFractionDigits: 0 });
  },

  // ---------------- Public Stats & Simulator ----------------
  async loadPublicStats() {
    try {
      const s = await this.api("/api/stats");
      document.getElementById("statCrops").textContent = s.total_crops;
      document.getElementById("statSecuredValue").textContent = this.formatINR(s.pipeline_value_inr);
      document.getElementById("statAvgMatch").textContent = `${s.avg_compatibility_score}%`;
      document.getElementById("statLatency").textContent = `${s.query_latency_ms} ms`;
    } catch (e) {
      console.warn("Stats load skipped", e);
    }
  },

  async runHeroSimulator() {
    const payload = {
      farmer_rate: parseFloat(document.getElementById("simFarmerRate").value) || 2450,
      farmer_qty: parseFloat(document.getElementById("simFarmerQty").value) || 120,
      farmer_advance: parseFloat(document.getElementById("simFarmerAdv").value) || 45000,
      price_confirmation: "Fixed",
      buyer_rate: parseFloat(document.getElementById("simBuyerRate").value) || 2480,
      buyer_qty: parseFloat(document.getElementById("simBuyerQty").value) || 100,
      buyer_advance: parseFloat(document.getElementById("simFarmerAdv").value) || 45000,
      contract_model: document.getElementById("simContractModel").value,
    };
    try {
      const res = await this.api("/api/analyze", { method: "POST", body: JSON.stringify(payload) });
      document.getElementById("simScoreNum").textContent = `${res.compatibility_score}%`;
      document.getElementById("simVerdictBadge").textContent = res.verdict;
      document.getElementById("simTotalValue").textContent = this.formatINR(res.total_contract_value);
      document.getElementById("simFarmerProfit").textContent = this.formatINR(res.estimated_farmer_profit);
      document.getElementById("simMarginPct").textContent = `${res.profit_margin_pct}%`;
    } catch (e) {
      console.error(e);
    }
  },

  // ---------------- Auth & Navigation ----------------
  openModal(id) { document.getElementById(id).classList.remove("hidden"); },
  closeModal(id) { document.getElementById(id).classList.add("hidden"); },

  openAuthModal(mode = "login", role = "farmer") {
    this.setAuthRole(role);
    this.setAuthMode(mode);
    this.openModal("authModal");
  },

  setAuthRole(role) {
    this.authRole = role;
    document.getElementById("authRoleFarmer").classList.toggle("active", role === "farmer");
    document.getElementById("authRoleBuyer").classList.toggle("active", role === "buyer");
    document.getElementById("regOrgLabel").childNodes[0].textContent =
      role === "farmer" ? "Farm Name * " : "Company / Buyer Name * ";
    document.getElementById("regSizeLabel").childNodes[0].textContent =
      role === "farmer" ? "Farm Size & Irrigation " : "Business / Processing Type ";
    document.getElementById("loginEmail").placeholder =
      role === "farmer" ? "farmer@demo.in" : "buyer@demo.in";
  },

  setAuthMode(mode) {
    this.authMode = mode;
    document.getElementById("authModeLogin").classList.toggle("active", mode === "login");
    document.getElementById("authModeRegister").classList.toggle("active", mode === "register");
    document.getElementById("loginForm").classList.toggle("hidden", mode !== "login");
    document.getElementById("registerForm").classList.toggle("hidden", mode !== "register");
  },

  fillDemoCreds() {
    document.getElementById("loginEmail").value =
      this.authRole === "farmer" ? "farmer@demo.in" : "buyer@demo.in";
    document.getElementById("loginPassword").value =
      this.authRole === "farmer" ? "farmer123" : "buyer123";
  },

  async demoLogin(role) {
    try {
      const email = role === "farmer" ? "farmer@demo.in" : "buyer@demo.in";
      const password = role === "farmer" ? "farmer123" : "buyer123";
      const data = await this.api("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password, role }),
      });
      this.token = data.token;
      this.user = data.user;
      localStorage.setItem("scf_token", this.token);
      this.toast(`Signed in as Demo ${role.toUpperCase()}: ${this.user.full_name}`);
      this.enterDashboard();
    } catch (e) {
      this.toast(e.message, true);
    }
  },

  async handleLogin(e) {
    e.preventDefault();
    try {
      const data = await this.api("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({
          email: document.getElementById("loginEmail").value,
          password: document.getElementById("loginPassword").value,
          role: this.authRole,
        }),
      });
      this.token = data.token;
      this.user = data.user;
      localStorage.setItem("scf_token", this.token);
      this.closeModal("authModal");
      this.toast(`Welcome back, ${this.user.full_name}!`);
      this.enterDashboard();
    } catch (err) {
      this.toast(err.message, true);
    }
  },

  async handleRegister(e) {
    e.preventDefault();
    try {
      const data = await this.api("/api/auth/register", {
        method: "POST",
        body: JSON.stringify({
          role: this.authRole,
          full_name: document.getElementById("regName").value,
          phone: document.getElementById("regPhone").value,
          email: document.getElementById("regEmail").value,
          password: document.getElementById("regPassword").value,
          organization_or_farm: document.getElementById("regOrg").value,
          location: document.getElementById("regLocation").value,
          farm_size_or_type: document.getElementById("regSize").value,
          upi_or_bank: document.getElementById("regUpi").value,
        }),
      });
      this.token = data.token;
      this.user = data.user;
      localStorage.setItem("scf_token", this.token);
      this.closeModal("authModal");
      this.toast("Account registered & synced to AWS Cloud!");
      this.enterDashboard();
    } catch (err) {
      this.toast(err.message, true);
    }
  },

  logout(silent = false) {
    this.token = null;
    this.user = null;
    localStorage.removeItem("scf_token");
    document.getElementById("landingView").classList.remove("hidden");
    document.getElementById("dashboardView").classList.add("hidden");
    document.getElementById("navGuestActions").classList.remove("hidden");
    document.getElementById("navUserActions").classList.add("hidden");
    if (!silent) this.toast("Logged out safely.");
    this.loadPublicStats();
  },

  goHome() {
    if (this.user) {
      this.switchTab(this.user.role === "farmer" ? "tabFarmerCrops" : "tabBuyerMarket");
    } else {
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
  },

  // ---------------- Dashboard Setup ----------------
  enterDashboard() {
    document.getElementById("landingView").classList.add("hidden");
    document.getElementById("dashboardView").classList.remove("hidden");
    document.getElementById("navGuestActions").classList.add("hidden");
    document.getElementById("navUserActions").classList.remove("hidden");

    document.getElementById("userRoleBadge").textContent = this.user.role.toUpperCase();
    document.getElementById("navUserName").textContent = this.user.full_name;
    document.getElementById("dashWelcomeTitle").textContent =
      `${this.user.role === "farmer" ? "🌾" : "🏭"} ${this.user.organization_or_farm}`;
    document.getElementById("dashWelcomeSub").textContent =
      `${this.user.full_name} • ${this.user.location}`;

    const tabsEl = document.getElementById("dashTabs");
    if (this.user.role === "farmer") {
      tabsEl.innerHTML = `
        <button class="dash-tab active" data-tab="tabFarmerCrops" onclick="app.switchTab('tabFarmerCrops', this)">My Crops & Add Crop</button>
        <button class="dash-tab" data-tab="tabFarmerContracts" onclick="app.switchTab('tabFarmerContracts', this)">Buyer Interests & Contracts</button>
        <button class="dash-tab" data-tab="tabAwsCloud" onclick="app.switchTab('tabAwsCloud', this)">AWS Cloud Telemetry</button>
      `;
      this.switchTab("tabFarmerCrops");
      setTimeout(() => this.initFarmerMap(), 120);
    } else {
      tabsEl.innerHTML = `
        <button class="dash-tab active" data-tab="tabBuyerMarket" onclick="app.switchTab('tabBuyerMarket', this)">Browse Crop Marketplace</button>
        <button class="dash-tab" data-tab="tabBuyerContracts" onclick="app.switchTab('tabBuyerContracts', this)">Check Contract Status</button>
        <button class="dash-tab" data-tab="tabAwsCloud" onclick="app.switchTab('tabAwsCloud', this)">AWS Cloud Telemetry</button>
      `;
      this.switchTab("tabBuyerMarket");
    }
  },

  switchTab(tabId, btnEl = null) {
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.add("hidden"));
    document.getElementById(tabId).classList.remove("hidden");

    document.querySelectorAll(".dash-tab").forEach((b) => {
      b.classList.toggle("active", b.dataset.tab === tabId);
    });
    if (btnEl) btnEl.classList.add("active");

    if (tabId === "tabFarmerCrops") {
      this.loadFarmerCrops();
      setTimeout(() => this.farmerMap && this.farmerMap.invalidateSize(), 150);
    } else if (tabId === "tabFarmerContracts" || tabId === "tabBuyerContracts") {
      this.loadContracts();
    } else if (tabId === "tabBuyerMarket") {
      this.loadMarketplace();
    } else if (tabId === "tabAwsCloud") {
      this.loadAwsStatus();
    }
  },

  // ---------------- Profile Management ----------------
  openProfileModal() {
    document.getElementById("profName").value = this.user.full_name || "";
    document.getElementById("profPhone").value = this.user.phone || "";
    document.getElementById("profOrg").value = this.user.organization_or_farm || "";
    document.getElementById("profLocation").value = this.user.location || "";
    document.getElementById("profSize").value = this.user.farm_size_or_type || "";
    document.getElementById("profUpi").value = this.user.upi_or_bank || "";
    this.openModal("profileModal");
  },

  async handleUpdateProfile(e) {
    e.preventDefault();
    try {
      const data = await this.api("/api/auth/profile", {
        method: "PUT",
        body: JSON.stringify({
          full_name: document.getElementById("profName").value,
          phone: document.getElementById("profPhone").value,
          organization_or_farm: document.getElementById("profOrg").value,
          location: document.getElementById("profLocation").value,
          farm_size_or_type: document.getElementById("profSize").value,
          upi_or_bank: document.getElementById("profUpi").value,
        }),
      });
      this.user = data.user;
      this.closeModal("profileModal");
      this.enterDashboard();
      this.toast("Profile updated in AWS RDS!");
    } catch (err) {
      this.toast(err.message, true);
    }
  },

  // ---------------- Farmer: Map & Crop CRUD ----------------
  initFarmerMap() {
    const el = document.getElementById("farmerMapPicker");
    if (!el || typeof L === "undefined") return;
    if (this.farmerMap) {
      this.farmerMap.invalidateSize();
      return;
    }
    const lat = parseFloat(document.getElementById("cropLat").value) || 19.9975;
    const lng = parseFloat(document.getElementById("cropLng").value) || 73.7898;
    this.farmerMap = L.map("farmerMapPicker").setView([lat, lng], 7);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap",
    }).addTo(this.farmerMap);
    this.farmerMarker = L.marker([lat, lng]).addTo(this.farmerMap);

    this.farmerMap.on("click", (e) => {
      const { lat: newLat, lng: newLng } = e.latlng;
      document.getElementById("cropLat").value = newLat.toFixed(4);
      document.getElementById("cropLng").value = newLng.toFixed(4);
      this.farmerMarker.setLatLng([newLat, newLng]);
    });
  },

  detectGPS() {
    if (!navigator.geolocation) {
      this.toast("Browser geolocation unavailable; click map to pin location.", true);
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const lat = pos.coords.latitude;
        const lng = pos.coords.longitude;
        document.getElementById("cropLat").value = lat.toFixed(4);
        document.getElementById("cropLng").value = lng.toFixed(4);
        if (this.farmerMap && this.farmerMarker) {
          this.farmerMarker.setLatLng([lat, lng]);
          this.farmerMap.setView([lat, lng], 12);
        }
        this.toast("GPS coordinates captured!");
      },
      () => this.toast("Location permission denied; pin manually on the map.", true)
    );
  },

  async loadFarmerCrops() {
    const search = document.getElementById("farmerCropSearch").value;
    const sowing = document.getElementById("farmerSowingFilter").value;
    const params = new URLSearchParams({ farmer_id: this.user.id });
    if (search) params.append("search", search);
    if (sowing) params.append("sowing_date", sowing);

    const data = await this.api(`/api/crops?${params.toString()}`);
    const list = document.getElementById("farmerCropsList");
    if (!data.crops.length) {
      list.innerHTML = `<p class="muted-text">No crops listed yet. Use the form on the left to publish your first crop.</p>`;
      return;
    }
    list.innerHTML = data.crops
      .map(
        (c) => `
      <div class="crop-card">
        <div class="crop-card-top">
          <div>
            <span class="mono-tag">${c.crop_code}</span>
            <h4>${c.crop_name} ${c.variety ? `<small class="muted-text">(${c.variety})</small>` : ""}</h4>
          </div>
          <div>
            <span class="badge ${c.price_confirmation === "Fixed" ? "badge-fixed" : "badge-neg"}">${c.price_confirmation}</span>
            <span class="badge ${c.status === "Open" ? "badge-open" : "badge-contracted"}">${c.status}</span>
          </div>
        </div>
        <div class="crop-meta-grid">
          <div><span>Expected Rate</span><strong>${this.formatINR(c.expected_rate)} / Qtl</strong></div>
          <div><span>Quantity</span><strong>${c.expected_quantity} Qtl</strong></div>
          <div><span>Expected Advance</span><strong>${this.formatINR(c.expected_advance)}</strong></div>
          <div><span>Harvest Date</span><strong>${c.harvesting_date}</strong></div>
        </div>
        <small class="muted-text">📍 ${c.location_name} (${c.latitude}, ${c.longitude})</small>
        <div class="card-footer-actions">
          <button class="btn btn-ghost btn-sm" onclick='app.editCrop(${JSON.stringify(c)})'>✏️ Edit</button>
          <button class="btn btn-reject btn-sm" onclick="app.deleteCrop(${c.id})">Delete</button>
        </div>
      </div>
    `
      )
      .join("");
  },

  async handleSaveCrop(e) {
    e.preventDefault();
    const editId = document.getElementById("editCropId").value;
    const payload = {
      crop_code: document.getElementById("cropCode").value || null,
      crop_name: document.getElementById("cropName").value,
      variety: document.getElementById("cropVariety").value,
      sowing_date: document.getElementById("sowingDate").value,
      harvesting_date: document.getElementById("harvestingDate").value,
      expected_rate: parseFloat(document.getElementById("expectedRate").value),
      expected_quantity: parseFloat(document.getElementById("expectedQuantity").value),
      expected_advance: parseFloat(document.getElementById("expectedAdvance").value),
      price_confirmation: document.getElementById("priceConfirmation").value,
      location_name: document.getElementById("locationName").value,
      latitude: parseFloat(document.getElementById("cropLat").value),
      longitude: parseFloat(document.getElementById("cropLng").value),
      other_info: document.getElementById("otherInfo").value,
    };

    try {
      if (editId) {
        await this.api(`/api/crops/${editId}`, { method: "PUT", body: JSON.stringify(payload) });
        this.toast("Crop listing updated!");
      } else {
        await this.api("/api/crops", { method: "POST", body: JSON.stringify(payload) });
        this.toast("Crop published to AWS Cloud!");
      }
      this.resetCropForm();
      this.loadFarmerCrops();
    } catch (err) {
      this.toast(err.message, true);
    }
  },

  editCrop(c) {
    document.getElementById("editCropId").value = c.id;
    document.getElementById("cropFormTitle").textContent = `Edit Crop (${c.crop_code})`;
    document.getElementById("cropSubmitBtn").textContent = "Update Crop Listing";
    document.getElementById("cropCancelEditBtn").classList.remove("hidden");
    document.getElementById("cropCode").value = c.crop_code;
    document.getElementById("cropName").value = c.crop_name;
    document.getElementById("cropVariety").value = c.variety || "";
    document.getElementById("sowingDate").value = c.sowing_date;
    document.getElementById("harvestingDate").value = c.harvesting_date;
    document.getElementById("expectedRate").value = c.expected_rate;
    document.getElementById("expectedQuantity").value = c.expected_quantity;
    document.getElementById("expectedAdvance").value = c.expected_advance;
    document.getElementById("priceConfirmation").value = c.price_confirmation;
    document.getElementById("locationName").value = c.location_name;
    document.getElementById("cropLat").value = c.latitude;
    document.getElementById("cropLng").value = c.longitude;
    document.getElementById("otherInfo").value = c.other_info || "";
    if (this.farmerMap && this.farmerMarker) {
      this.farmerMarker.setLatLng([c.latitude, c.longitude]);
      this.farmerMap.setView([c.latitude, c.longitude], 10);
    }
    window.scrollTo({ top: 0, behavior: "smooth" });
  },

  resetCropForm() {
    document.getElementById("cropForm").reset();
    document.getElementById("editCropId").value = "";
    document.getElementById("cropFormTitle").textContent = "Add New Crop Listing";
    document.getElementById("cropSubmitBtn").textContent = "Publish Crop to Cloud";
    document.getElementById("cropCancelEditBtn").classList.add("hidden");
  },

  async deleteCrop(id) {
    if (!confirm("Delete this crop listing?")) return;
    try {
      await this.api(`/api/crops/${id}`, { method: "DELETE" });
      this.toast("Crop deleted.");
      this.loadFarmerCrops();
    } catch (err) {
      this.toast(err.message, true);
    }
  },

  // ---------------- Buyer: Marketplace & Show Interest ----------------
  async loadMarketplace() {
    const search = document.getElementById("marketSearch").value;
    const loc = document.getElementById("marketLocation").value;
    const priceType = document.getElementById("marketPriceType").value;
    const params = new URLSearchParams();
    if (search) params.append("search", search);
    if (loc) params.append("location", loc);
    if (priceType !== "All") params.append("price_confirmation", priceType);

    const data = await this.api(`/api/crops?${params.toString()}`);
    this.marketplaceCrops = data.crops;
    const grid = document.getElementById("marketplaceGrid");

    if (!data.crops.length) {
      grid.innerHTML = `<p class="muted-text">No crops match your current filters.</p>`;
    } else {
      grid.innerHTML = data.crops
        .map(
          (c) => `
        <div class="crop-card">
          <div class="crop-card-top">
            <div>
              <span class="mono-tag">${c.crop_code}</span>
              <h4>${c.crop_name}</h4>
              <small class="muted-text">${c.farmer_name} • ${c.farm_name}</small>
            </div>
            <span class="badge ${c.price_confirmation === "Fixed" ? "badge-fixed" : "badge-neg"}">${c.price_confirmation}</span>
          </div>
          <div class="crop-meta-grid">
            <div><span>Expected Rate</span><strong>${this.formatINR(c.expected_rate)} / Qtl</strong></div>
            <div><span>Available Qty</span><strong>${c.expected_quantity} Qtl</strong></div>
            <div><span>Advance Req.</span><strong>${this.formatINR(c.expected_advance)}</strong></div>
            <div><span>Harvest Date</span><strong>${c.harvesting_date}</strong></div>
          </div>
          <p class="muted-text">📍 ${c.location_name}</p>
          <div class="card-footer-actions">
            <span class="badge ${c.status === "Open" ? "badge-open" : "badge-contracted"}">${c.status}</span>
            <button class="btn btn-gold btn-sm" onclick='app.openInterestModal(${JSON.stringify(c)})'>
              Show Interest &amp; Contract
            </button>
          </div>
        </div>
      `
        )
        .join("");
    }

    if (this.buyerMapVisible) this.renderBuyerMap();
  },

  toggleBuyerMap() {
    this.buyerMapVisible = !this.buyerMapVisible;
    document.getElementById("buyerMapContainer").classList.toggle("hidden", !this.buyerMapVisible);
    document.getElementById("toggleMapBtn").textContent = this.buyerMapVisible ? "📋 Grid Only" : "🗺️ Map View";
    if (this.buyerMapVisible) {
      setTimeout(() => this.renderBuyerMap(), 120);
    }
  },

  renderBuyerMap() {
    if (typeof L === "undefined") return;
    if (this.buyerMap) {
      this.buyerMap.remove();
    }
    this.buyerMap = L.map("buyerMarketplaceMap").setView([19.65, 74.15], 7);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap",
    }).addTo(this.buyerMap);

    this.marketplaceCrops.forEach((c) => {
      L.marker([c.latitude, c.longitude])
        .addTo(this.buyerMap)
        .bindPopup(
          `<strong>${c.crop_name} (${c.crop_code})</strong><br/>${c.location_name}<br/>Rate: ${this.formatINR(c.expected_rate)}/Qtl • ${c.expected_quantity} Qtl`
        );
    });
  },

  openInterestModal(crop) {
    this.selectedCropForInterest = crop;
    document.getElementById("interestCropId").value = crop.id;
    document.getElementById("interestCropTitle").textContent = `${crop.crop_name} (${crop.crop_code})`;
    document.getElementById("interestCropMeta").textContent =
      `Farmer: ${crop.farmer_name} (${crop.location_name}) • Asking ${this.formatINR(crop.expected_rate)}/Qtl for ${crop.expected_quantity} Qtl (${crop.price_confirmation})`;

    document.getElementById("offerRate").value = crop.expected_rate;
    document.getElementById("offerQty").value = crop.expected_quantity;
    document.getElementById("offerAdvance").value = crop.expected_advance;
    document.getElementById("offerNotes").value = "";
    this.openModal("interestModal");
    this.updateModalAnalysis();
  },

  async updateModalAnalysis() {
    const c = this.selectedCropForInterest;
    if (!c) return;
    const payload = {
      farmer_rate: c.expected_rate,
      farmer_qty: c.expected_quantity,
      farmer_advance: c.expected_advance,
      price_confirmation: c.price_confirmation,
      buyer_rate: parseFloat(document.getElementById("offerRate").value) || c.expected_rate,
      buyer_qty: parseFloat(document.getElementById("offerQty").value) || c.expected_quantity,
      buyer_advance: parseFloat(document.getElementById("offerAdvance").value) || 0,
      contract_model: document.getElementById("offerModel").value,
    };
    const res = await this.api("/api/analyze", { method: "POST", body: JSON.stringify(payload) });
    document.getElementById("modalScoreValue").textContent = `${res.compatibility_score}%`;
    document.getElementById("modalVerdictText").textContent = res.verdict;
    document.getElementById("modalTotalVal").textContent = this.formatINR(res.total_contract_value);
    document.getElementById("modalBalanceVal").textContent = this.formatINR(res.balance_on_delivery);
    document.getElementById("modalProfitVal").textContent = this.formatINR(res.estimated_farmer_profit);
  },

  async handleSubmitContract(e) {
    e.preventDefault();
    try {
      const res = await this.api("/api/contracts", {
        method: "POST",
        body: JSON.stringify({
          crop_id: parseInt(document.getElementById("interestCropId").value, 10),
          contract_model: document.getElementById("offerModel").value,
          offered_rate: parseFloat(document.getElementById("offerRate").value),
          requested_quantity: parseFloat(document.getElementById("offerQty").value),
          offered_advance: parseFloat(document.getElementById("offerAdvance").value),
          buyer_notes: document.getElementById("offerNotes").value,
        }),
      });
      this.closeModal("interestModal");
      this.toast(`Smart Contract ${res.contract_code} sent to Farmer & archived to AWS!`);
      this.switchTab("tabBuyerContracts");
    } catch (err) {
      this.toast(err.message, true);
    }
  },

  // ---------------- Contracts View & Farmer Accept/Reject ----------------
  async loadContracts() {
    const data = await this.api("/api/contracts");
    this.allContracts = data.contracts;
    this.renderContracts();
  },

  filterContracts(status, btnEl) {
    this.contractFilter = status;
    btnEl.parentElement.querySelectorAll(".pill").forEach((p) => p.classList.remove("active"));
    btnEl.classList.add("active");
    this.renderContracts();
  },

  renderContracts() {
    const targetId = this.user.role === "farmer" ? "farmerContractsList" : "buyerContractsList";
    const container = document.getElementById(targetId);
    const items =
      this.contractFilter === "All"
        ? this.allContracts
        : this.allContracts.filter((c) => c.status === this.contractFilter);

    if (!items.length) {
      container.innerHTML = `<p class="muted-text">No contracts found in this category.</p>`;
      return;
    }

    container.innerHTML = items
      .map((ct) => {
        const badgeCls =
          ct.status === "Accepted"
            ? "badge-accepted"
            : ct.status === "Rejected"
            ? "badge-rejected"
            : "badge-pending";
        const counterpart =
          this.user.role === "farmer"
            ? `Buyer: <strong>${ct.buyer_name}</strong> (${ct.buyer_org}) • ${ct.buyer_phone}`
            : `Farmer: <strong>${ct.farmer_name}</strong> (${ct.farm_name}) • ${ct.farmer_phone}`;

        const actionButtons =
          this.user.role === "farmer" && ct.status === "Pending"
            ? `
            <button class="btn btn-accept btn-sm" onclick="app.respondContract(${ct.id}, 'Accepted')">✓ Accept Contract</button>
            <button class="btn btn-reject btn-sm" onclick="app.respondContract(${ct.id}, 'Rejected')">✕ Reject</button>
          `
            : "";

        return `
        <div class="contract-card">
          <div class="crop-card-top">
            <div>
              <span class="mono-tag">${ct.contract_code}</span>
              <h4>${ct.crop_name} (${ct.crop_code})</h4>
              <small class="muted-text">${counterpart}</small>
            </div>
            <span class="badge ${badgeCls}">${ct.status}</span>
          </div>

          <div class="contract-score-bar">
            <span>Bidirectional Match: <strong>${ct.compatibility_score}%</strong></span>
            <span>${ct.analysis.contract_model_label}</span>
          </div>

          <div class="crop-meta-grid">
            <div><span>Offered Rate</span><strong>${this.formatINR(ct.offered_rate)} / Qtl</strong></div>
            <div><span>Quantity</span><strong>${ct.requested_quantity} Qtl</strong></div>
            <div><span>Advance</span><strong>${this.formatINR(ct.offered_advance)}</strong></div>
            <div><span>Total Value</span><strong>${this.formatINR(ct.total_value)}</strong></div>
          </div>

          ${ct.buyer_notes ? `<p class="muted-text"><strong>Buyer Note:</strong> ${ct.buyer_notes}</p>` : ""}
          ${ct.farmer_response_notes ? `<p class="muted-text"><strong>Farmer Note:</strong> ${ct.farmer_response_notes}</p>` : ""}

          <div class="hash-box" title="Smart Contract SHA-256 Hash">SHA-256: ${ct.contract_hash}</div>

          <div class="card-footer-actions">
            <div style="display:flex;gap:8px;">${actionButtons}</div>
            <button class="btn btn-ghost btn-sm" onclick='app.openCertificate(${JSON.stringify(ct)})'>📄 View Contract</button>
          </div>
        </div>
      `;
      })
      .join("");
  },

  async respondContract(contractId, decision) {
    const note = prompt(
      decision === "Accepted"
        ? "Optional confirmation note for the Buyer:"
        : "Reason for rejecting this proposal:"
    );
    if (note === null) return;
    try {
      await this.api(`/api/contracts/${contractId}/respond`, {
        method: "PATCH",
        body: JSON.stringify({ decision, farmer_response_notes: note }),
      });
      this.toast(`Contract ${decision} & synced to AWS S3!`);
      this.loadContracts();
    } catch (err) {
      this.toast(err.message, true);
    }
  },

  openCertificate(ct) {
    document.getElementById("certificateBody").innerHTML = `
      <div class="cert-header">
        <span class="mono-tag">AWS CLOUD SMART CONTRACT CERTIFICATE</span>
        <h2>Agricultural Production &amp; Fixed-Price Agreement</h2>
        <p class="muted-text">Contract ID: <strong>${ct.contract_code}</strong> • Status: <strong>${ct.status.toUpperCase()}</strong></p>
      </div>
      <div class="cert-grid">
        <div class="cert-box">
          <h4>🌾 Producer (Farmer)</h4>
          <div><strong>${ct.farmer_name}</strong></div>
          <div>${ct.farm_name}</div>
          <div>Location: ${ct.location_name}</div>
          <div>Contact: ${ct.farmer_phone}</div>
        </div>
        <div class="cert-box">
          <h4>🏭 Off-Taker (Buyer)</h4>
          <div><strong>${ct.buyer_name}</strong></div>
          <div>${ct.buyer_org}</div>
          <div>Location: ${ct.buyer_location}</div>
          <div>Contact: ${ct.buyer_phone}</div>
        </div>
      </div>
      <div class="cert-box" style="margin-bottom:12px;">
        <h4>📋 Agreed Crop &amp; Settlement Terms</h4>
        <div class="crop-meta-grid" style="margin:8px 0 0;background:#fff;">
          <div><span>Crop &amp; Code</span><strong>${ct.crop_name} (${ct.crop_code})</strong></div>
          <div><span>Contract Model</span><strong>${ct.analysis.contract_model_label}</strong></div>
          <div><span>Agreed Rate</span><strong>${this.formatINR(ct.offered_rate)} / Quintal</strong></div>
          <div><span>Contracted Quantity</span><strong>${ct.requested_quantity} Quintals</strong></div>
          <div><span>Advance Payable</span><strong>${this.formatINR(ct.offered_advance)}</strong></div>
          <div><span>Total Contract Value</span><strong>${this.formatINR(ct.total_value)}</strong></div>
        </div>
      </div>
      <div class="hash-box">
        <strong>Immutable SHA-256 Hash:</strong> ${ct.contract_hash}<br/>
        <strong>AWS S3 Archive URI:</strong> ${ct.s3_uri}
      </div>
    `;
    this.openModal("certificateModal");
  },

  // ---------------- AWS Cloud Telemetry ----------------
  async loadAwsStatus() {
    try {
      const data = await this.api("/api/aws/status");
      document.getElementById("awsRegionBadge").textContent = data.region;
      document.getElementById("awsNodesGrid").innerHTML = data.architecture_nodes
        .map(
          (n) => `
        <div class="aws-node">
          <strong>${n.service}</strong>
          <span>${n.role}</span>
          <span class="badge badge-accepted">${n.status}</span>
        </div>
      `
        )
        .join("");

      const logs = data.recent_transactions || [];
      document.getElementById("awsLogsBody").innerHTML = logs
        .map(
          (l) => `
        <tr>
          <td><strong>${l.operation}</strong><br/><small class="muted-text">${l.details}</small></td>
          <td>${l.actor_role}</td>
          <td><span class="mono-tag">${l.aws_node}</span></td>
          <td><strong>${l.latency_ms} ms</strong></td>
        </tr>
      `
        )
        .join("");

      this.renderAwsChart(logs.slice().reverse());
    } catch (e) {
      console.error(e);
    }
  },

  renderAwsChart(logs) {
    const canvas = document.getElementById("awsLatencyChart");
    if (!canvas || typeof Chart === "undefined") return;
    if (this.awsChart) this.awsChart.destroy();
    this.awsChart = new Chart(canvas, {
      type: "line",
      data: {
        labels: logs.map((l) => l.operation),
        datasets: [
          {
            label: "Execution Latency (ms)",
            data: logs.map((l) => l.latency_ms),
            borderColor: "#0d261c",
            backgroundColor: "rgba(212, 168, 67, 0.28)",
            borderWidth: 2.5,
            fill: true,
            tension: 0.35,
          },
        ],
      },
      options: {
        responsive: true,
        plugins: { legend: { display: false } },
        scales: { y: { beginAtZero: true } },
      },
    });
  },
};

document.addEventListener("DOMContentLoaded", () => app.init());
