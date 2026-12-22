// People Board: who is at work and who is away, documents, insurance and tickets. The page itself is
// public/js/ksa_people_board.bundle.js
frappe.pages["ksa-people-board"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("People Board"), single_column: true });
	frappe.require("ksa_people_board.bundle.js", () => {
		wrapper.ksa_board = new frappe.ksa_people_board(page);
	});
};

frappe.pages["ksa-people-board"].on_page_show = function (wrapper) {
	wrapper.ksa_board && wrapper.ksa_board.shown();
};
