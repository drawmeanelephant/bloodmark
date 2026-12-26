(function () {
  "use strict";
  document.querySelectorAll(".bloodmark-slider").forEach(function (slider) {
    var list = slider.querySelector("ol");
    var items = Array.prototype.slice.call(list.children);
    var current = 0;
    var controls = document.createElement("div");
    controls.className = "bloodmark-slider__controls";
    function button(label, delta) {
      var element = document.createElement("button");
      element.type = "button";
      element.textContent = label;
      element.addEventListener("click", function () {
        current = (current + delta + items.length) % items.length;
        items[current].focus();
      });
      return element;
    }
    items.forEach(function (item) { item.tabIndex = -1; });
    controls.appendChild(button("Previous slide", -1));
    controls.appendChild(button("Next slide", 1));
    slider.insertBefore(controls, list);
  });
}());
