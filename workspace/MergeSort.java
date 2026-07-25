import java.util.Arrays;

/**
 * 归并排序 (Merge Sort)
 * 时间复杂度: 始终 O(n log n)
 * 空间复杂度: O(n)（需要临时数组）
 * 稳定排序
 */
public class MergeSort {

    /**
     * 归并排序入口
     * @param arr 待排序数组
     */
    public static void mergeSort(int[] arr) {
        if (arr == null || arr.length <= 1) {
            return;
        }
        int[] temp = new int[arr.length];
        mergeSort(arr, 0, arr.length - 1, temp);
    }

    /**
     * 递归分割
     */
    private static void mergeSort(int[] arr, int left, int right, int[] temp) {
        if (left >= right) {
            return;
        }
        int mid = left + (right - left) / 2;
        // 分割左半
        mergeSort(arr, left, mid, temp);
        // 分割右半
        mergeSort(arr, mid + 1, right, temp);
        // 合并左右
        merge(arr, left, mid, right, temp);
    }

    /**
     * 合并两个有序子数组
     */
    private static void merge(int[] arr, int left, int mid, int right, int[] temp) {
        int i = left;      // 左半指针
        int j = mid + 1;   // 右半指针
        int k = left;      // 临时数组指针

        // 两路归并
        while (i <= mid && j <= right) {
            if (arr[i] <= arr[j]) {
                temp[k++] = arr[i++];
            } else {
                temp[k++] = arr[j++];
            }
        }
        // 剩余左半
        while (i <= mid) {
            temp[k++] = arr[i++];
        }
        // 剩余右半
        while (j <= right) {
            temp[k++] = arr[j++];
        }
        // 拷贝回原数组
        for (int p = left; p <= right; p++) {
            arr[p] = temp[p];
        }
    }

    // --- 测试用例 ---
    public static void main(String[] args) {
        int[] arr1 = {5, 2, 8, 1, 9, 3, 7, 4, 6};
        int[] arr2 = {};
        int[] arr3 = {1};
        int[] arr4 = {3, 3, 3, 3};
        int[] arr5 = {10, 9, 8, 7, 6};

        System.out.println("原始: " + Arrays.toString(arr1));
        mergeSort(arr1);
        System.out.println("排序: " + Arrays.toString(arr1));

        mergeSort(arr2);
        System.out.println("空数组: " + Arrays.toString(arr2));

        mergeSort(arr3);
        System.out.println("单元素: " + Arrays.toString(arr3));

        mergeSort(arr4);
        System.out.println("全相等: " + Arrays.toString(arr4));

        mergeSort(arr5);
        System.out.println("逆序:   " + Arrays.toString(arr5));
    }
}
