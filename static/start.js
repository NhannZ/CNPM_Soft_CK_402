// Khởi tạo phiên và điều hướng.
(async()=>{try{me=await api('me');await navigate(has()?'home':has('waiter','cashier')?'tables':'stock')}catch(e){loginView()}})();
