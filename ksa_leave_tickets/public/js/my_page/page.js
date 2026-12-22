// v15 has a margin around the content of a page; v16 leaves it to the page
export const has_margins = (page) => parseFloat(getComputedStyle(page.main.closest(".page-body")[0] || page.main[0]).paddingLeft) > 0;
