import java.util.Arrays;

/**
 * 快速排序 (QuickSort)
 * 时间复杂度: 平均 O(n log n)，最坏 O(n²)
 * 空间复杂度: O(log n)（递归栈）
 * 不稳定排序
 */
public class QuickSort {

    /**
     * 快速排序入口
     * @param arr 待排序数组
     */
    public static void quickSort(int[] arr) {
        if (arr == null || arr.length <= 1) {
            return;
        }
        quickSort(arr, 0, arr.length - 1);
    }

    /**
     * 递归分区排序
     */
    private static void quickSort(int[] arr, int left, int right) {
        if (left >= right) {
            return;
        }
        int pivotIndex = partition(arr, left, right);
        quickSort(arr, left, pivotIndex - 1);
        quickSort(arr, pivotIndex + 1, right);
    }

    /**
     * 分区：选取最右元素为基准，小的放左边，大的放右边
     * @return 基准最终位置
     */
    private static int partition(int[] arr, int left, int right) {
        int pivot = arr[right];
        int i = left - 1; // i 指向"小于 pivot 的最后一个元素"

        for (int j = left; j < right; j++) {
            if (arr[j] < pivot) {
                i++;
                swap(arr, i, j);
            }
        }
        swap(arr, i + 1, right);
        return i + 1;
    }

    private static void swap(int[] arr, int i, int j) {
        int tmp = arr[i];
        arr[i] = arr[j];
        arr[j] = tmp;
    }

    // --- 测试用例 ---
    public static void main(String[] args) {
        int[] arr1 = {5, 2, 8, 1, 9, 3, 7, 4, 6};
        int[] arr2 = {};
        int[] arr3 = {1};
        int[] arr4 = {3, 3, 3, 3};
        int[] arr5 = {10, 9, 8, 7, 6};

        System.out.println("原始: " + Arrays.toString(arr1));
        quickSort(arr1);
        System.out.println("排序: " + Arrays.toString(arr1));

        quickSort(arr2);
        System.out.println("空数组: " + Arrays.toString(arr2));

        quickSort(arr3);
        System.out.println("单元素: " + Arrays.toString(arr3));

        quickSort(arr4);
        System.out.println("全相等: " + Arrays.toString(arr4));

        quickSort(arr5);
        System.out.println("逆序:   " + Arrays.toString(arr5));
    }
}
